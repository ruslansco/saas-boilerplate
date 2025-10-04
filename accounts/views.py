# Django core imports
from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.tokens import default_token_generator
from django.contrib.sites.shortcuts import get_current_site
from django.core.cache import cache
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.utils.http import urlsafe_base64_decode
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.http import (
    HttpResponse, JsonResponse, HttpResponseRedirect, 
    HttpResponseServerError, StreamingHttpResponse, HttpResponseBadRequest
)

# Python standard library
import logging

# Local app imports
from .models import User
from .services import GoogleRawLoginCredentials, GoogleRawLoginFlowService
from .utils import get_client_ip, generate_username, generate_user_token, generate_user_uid
from .forms import (
    EditUserForm, SignUpForm, SignInForm, PasswordResetForm, HeaderSignInForm, 
    UserProfileImageForm, UserSocialMediaForm, UserUsernameForm, PasswordResetNewPasswordForm
)
from .signals import user_signed_in

logger = logging.getLogger(__name__)


# Helper functions to reduce code duplication
def handle_ajax_response(request, success=True, message='', redirect_url='', errors=None, status=200):
    """
    Helper function to handle AJAX responses consistently across views.
    """
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        response_data = {
            'success': success,
            'message': message,
        }
        if redirect_url:
            response_data['redirect_url'] = redirect_url
        if errors:
            response_data['errors'] = errors
        
        return JsonResponse(response_data, status=status if not success else 200)
    return None


def track_failed_attempts(request, attempt_type='signin'):
    """
    Track failed authentication attempts for security monitoring.
    """
    client_ip = get_client_ip(request)
    session_key = f'{attempt_type}_attempts'
    cache_key = f'failed_{attempt_type}_{client_ip}'
    
    # Track in session
    session_attempts = request.session.get(session_key, 0) + 1
    request.session[session_key] = session_attempts
    
    # Track in cache (1 hour expiry)
    failed_attempts = cache.get(cache_key, 0) + 1
    cache.set(cache_key, failed_attempts, 3600)
    
    return session_attempts, failed_attempts


def reset_security_tracking(request, attempt_type='signin'):
    """
    Reset security tracking on successful authentication.
    """
    client_ip = get_client_ip(request)
    session_key = f'{attempt_type}_attempts'
    cache_key = f'failed_{attempt_type}_{client_ip}'
    
    request.session.pop(session_key, None)
    cache.delete(cache_key)

#################### Google Login API #######################
class GoogleLoginRedirectApi(View):
    def get(self, request, *args, **kwargs):
        google_login_flow = GoogleRawLoginFlowService()
        authorization_url, state = google_login_flow.get_authorization_url(request)
        request.session["google_oauth2_state"] = state
        return redirect(authorization_url)


class GoogleLoginApi(View):
    class InputValidationForm(forms.Form):
        code = forms.CharField(required=False)
        error = forms.CharField(required=False)
        state = forms.CharField(required=False)

    def get(self, request, *args, **kwargs):
        input_form = self.InputValidationForm(data=request.GET)

        if not input_form.is_valid():
            messages.error(request, "Invalid request parameters.")
            return redirect("accounts:auth_signin")

        validated_data = input_form.cleaned_data

        code = validated_data["code"] if validated_data.get("code") != "" else None
        error = validated_data["error"] if validated_data.get("error") != "" else None
        state = validated_data["state"] if validated_data.get("state") != "" else None

        # Handle OAuth errors from Google
        if error is not None:
            error_messages = {
                'access_denied': 'Google sign-in was cancelled.',
                'invalid_request': 'Invalid Google sign-in request.',
                'unauthorized_client': 'Google sign-in is not properly configured.',
                'unsupported_response_type': 'Google sign-in configuration error.',
                'invalid_scope': 'Invalid Google sign-in permissions.',
                'server_error': 'Google sign-in server error. Please try again.',
                'temporarily_unavailable': 'Google sign-in is temporarily unavailable.'
            }
            error_message = error_messages.get(error, f"Google sign-in error: {error}")
            messages.error(request, error_message)
            logger.warning(f"Google OAuth error: {error} for user IP: {get_client_ip(request)}")
            return redirect("accounts:auth_signin")

        if code is None or state is None:
            messages.error(request, "Google sign-in failed. Please try again.")
            logger.warning(f"Missing code or state in Google OAuth callback. IP: {get_client_ip(request)}")
            return redirect("accounts:auth_signin")
        
        session_state = request.session.get("google_oauth2_state")
        if session_state is None:
            messages.error(request, "Google sign-in session expired. Please try again.")
            logger.warning(f"Missing session state for Google OAuth. IP: {get_client_ip(request)}")
            return redirect("accounts:auth_signin")

        del request.session["google_oauth2_state"]

        if state != session_state:   
            messages.error(request, "Google sign-in security check failed. Please try again.")
            logger.warning(f"State mismatch in Google OAuth. Expected: {session_state}, Got: {state}. IP: {get_client_ip(request)}")
            return redirect("accounts:auth_signin")
        
        try:
            google_login_flow = GoogleRawLoginFlowService()
            google_tokens = google_login_flow.get_tokens(code=code, request=request)

            id_token_decoded = google_tokens.decode_id_token()
            user_info = google_login_flow.get_user_info(google_tokens=google_tokens)
            user_email = id_token_decoded["email"]
            
            # Check if email is verified by Google
            if not id_token_decoded.get("email_verified", False):
                messages.error(request, "Please use a verified Google account.")
                logger.warning(f"Unverified Google account attempted sign-in: {user_email}")
                return redirect("accounts:auth_signin")
            
            user, created = User.objects.get_or_create(email=user_email)
            if created:
                user.first_name = user_info.get('given_name', '')
                user.last_name = user_info.get('family_name', '')
                user.full_name = user_info.get('name', f"{user.first_name} {user.last_name}".strip())
                user.is_email_verified = True  # Google accounts are pre-verified
                user.username = generate_username(user.first_name, user.last_name)
                
                # Import Google profile picture
                if user_info.get('picture'):
                    user.import_google_profile_image(user_info['picture'])
                
                user.save()
                
                # Send welcome email for new Google users
                current_site = get_current_site(request)
                try:
                    from .tasks import send_welcome_email
                    send_welcome_email.delay(user.email, user.full_name, current_site.domain)
                except ImportError:
                    # Fallback if welcome email task doesn't exist
                    pass
                
                messages.success(request, f'Welcome! Your Google account has been linked successfully.')
                logger.info(f"New user created via Google OAuth: {user_email}")
            else:
                # Update existing user's info if they signed in with Google
                if not user.profile_picture and user_info.get('picture'):
                    user.import_google_profile_image(user_info['picture'])
                if not user.is_email_verified:
                    user.is_email_verified = True
                user.save()
                messages.success(request, f"Welcome back, {user.first_name}!")
                logger.info(f"Existing user signed in via Google OAuth: {user_email}")
            
            if user is not None:
                login(request, user)
                user_signed_in.send(sender=None, user=user, request=request)
                return redirect('core:index')
            else:
                messages.error(request, "Sign-in failed. Please try again.")
                return redirect("accounts:auth_signin")

        except Exception as e:
            messages.error(request, "Google sign-in failed. Please try again or use email/password.")
            logger.error(f"Google OAuth error: {str(e)} for IP: {get_client_ip(request)}")
            return redirect("accounts:auth_signin")

#################### Standard Auth Views #######################
def auth_signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            first_name = form.cleaned_data.get('first_name')
            last_name = form.cleaned_data.get('last_name')
            password = form.cleaned_data.get('password')

            generated_username = generate_username(first_name, last_name)

            user = User.objects.create_user(
                username=generated_username,
                email=email,
                first_name=first_name.title(),
                last_name=last_name.title(),
                full_name=f"{first_name.title()} {last_name.title()}",
            )
            if user:
                user.set_password(password)  # Set the new password
                user.save()
                # Trigger the email sending asynchronously
                current_site = get_current_site(request)
                token = generate_user_token(user)
                uid = generate_user_uid(user.uuid)
                #send_verification_email.delay(user.email, user.full_name, uid, token, current_site.domain)
                
                # Reset security tracking on successful signup
                reset_security_tracking(request, 'signup')
                
                login(request, user)
                success_message = 'Your account has been successfully created.'
                messages.success(request, success_message)
                
                # Handle AJAX requests
                ajax_response = handle_ajax_response(
                    request, 
                    success=True, 
                    message=success_message,
                    redirect_url=reverse('core:index')
                )
                if ajax_response:
                    return ajax_response

                return redirect('core:index')
            else:
                error_message = 'User creation failed. Please try again.'
                messages.error(request, error_message)
                
                # Handle AJAX requests
                ajax_response = handle_ajax_response(
                    request, 
                    success=False, 
                    message=error_message,
                    errors={'__all__': [error_message]},
                    status=400
                )
                if ajax_response:
                    return ajax_response
                
                return render(request, 'signup.html', {'sign_up_form': form})
        else:
            # Track failed attempts
            track_failed_attempts(request, 'signup')
            
            # Handle AJAX requests
            ajax_response = handle_ajax_response(
                request, 
                success=False, 
                message='Please correct the errors below.',
                errors=form.errors,
                status=400
            )
            if ajax_response:
                return ajax_response
            
            # For non-AJAX requests, preserve form data and show errors
            for field, errors in form.errors.items():
                for error in errors:
                    if field == '__all__':
                        messages.error(request, error)
                    else:
                        messages.error(request, f"{field.title()}: {error}")
            
            # Return form with data preserved
            return render(request, 'signup.html', {'sign_up_form': form})
    else:
        form = SignUpForm()
    
    context = {
        'sign_up_form': form,
    }
    return render(request, 'signup.html', context)


def auth_signin(request):
    if request.user.is_authenticated:
        return redirect('core:index')

    if request.method == 'POST':
        form = SignInForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            password = form.cleaned_data.get('password')
            try:
                user = User.objects.get(email=email)
                user = authenticate(request, username=user.username, password=password)
                if user:
                    # Reset security tracking on successful login
                    client_ip = get_client_ip(request)
                    request.session.pop('signin_attempts', None)
                    cache.delete(f'failed_signin_{client_ip}')
                    
                    login(request, user)
                    user_signed_in.send(sender=None, user=user, request=request)  # Trigger custom signal
                    messages.success(request, "Successfully signed in")
                    
                    # Handle AJAX requests
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({
                            'success': True,
                            'message': 'Successfully signed in',
                            'redirect_url': reverse('core:index')
                        })

                    return redirect('core:index')
                else:
                    # Track failed attempts
                    client_ip = get_client_ip(request)
                    session_attempts = request.session.get('signin_attempts', 0) + 1
                    request.session['signin_attempts'] = session_attempts
                    failed_attempts = cache.get(f'failed_signin_{client_ip}', 0) + 1
                    cache.set(f'failed_signin_{client_ip}', failed_attempts, 3600)  # 1 hour
                    
                    messages.error(request, "Invalid credentials.")
                    
                    # Handle AJAX requests
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({
                            'success': False,
                            'message': 'Invalid credentials.',
                            'errors': {'__all__': ['Invalid credentials.']}
                        })
                    
                    return redirect('accounts:auth_signin')
            except User.DoesNotExist:
                # Track failed attempts
                client_ip = get_client_ip(request)
                session_attempts = request.session.get('signin_attempts', 0) + 1
                request.session['signin_attempts'] = session_attempts
                failed_attempts = cache.get(f'failed_signin_{client_ip}', 0) + 1
                cache.set(f'failed_signin_{client_ip}', failed_attempts, 3600)  # 1 hour
                
                messages.error(request, "Invalid credentials.")
                
                # Handle AJAX requests
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'message': 'Invalid credentials.',
                        'errors': {'__all__': ['Invalid credentials.']}
                    })
                
                return redirect('accounts:auth_signin')
        else:
            # Track failed attempts for form validation errors
            session_attempts = request.session.get('signin_attempts', 0) + 1
            request.session['signin_attempts'] = session_attempts
            
            # Handle AJAX requests
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': 'Please correct the errors below.',
                    'errors': form.errors
                })
            messages.error(request, form.errors.as_text())
    else:
        form = SignInForm()
    
    context = {
        'sign_in_form': form,
    }
    return render(request, 'signin.html', context)


def auth_signout(request):
    logout(request)
    messages.success(request, 'Successfully logged out')
    return redirect('core:index')


def auth_recover_account(request):
    if request.method == 'POST':
        password_reset_form = PasswordResetForm(request.POST)
        if password_reset_form.is_valid():
            email = password_reset_form.cleaned_data['email']
            try:
                user = User.objects.get(email=email)
                current_site = get_current_site(request)
                token = generate_user_token(user)
                uid = generate_user_uid(user.uuid)     
                if user.is_email_verified:  
                    #send_password_reset_email.delay(user.email, user.full_name, uid, token, current_site.domain)
                    messages.success(request, 'A password reset link has been sent to your email address.')
                    
                    # Handle AJAX requests
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({
                            'success': True,
                            'message': 'A password reset link has been sent to your email address.',
                            'redirect_url': reverse('accounts:auth_signin')
                        })

                    return redirect('accounts:auth_signin')
                else:
                    #send_verification_email.delay(user.email, user.full_name, uid, token, current_site.domain)
                    password_reset_form = PasswordResetForm()
                    messages.error(request, 'Account recovery failed. Please confirm your email by clicking the verification link sent to your inbox.')
                    
                    # Handle AJAX requests
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({
                            'success': False,
                            'message': 'Account recovery failed. Please confirm your email by clicking the verification link sent to your inbox.',
                            'redirect_url': reverse('accounts:auth_signin')
                        })

                    return redirect('accounts:auth_signin')

            except User.DoesNotExist:
                messages.error(request, 'Unable to recover account. Please check your email and try again.')
                
                # Handle AJAX requests
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'message': 'Unable to recover account. Please check your email and try again.',
                        'errors': {'email': ['Unable to recover account. Please check your email and try again.']}
                    })

                return redirect('accounts:auth_recover_account')
        else:
            # Handle AJAX requests
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': 'Please correct the errors below.',
                    'errors': password_reset_form.errors
                })
            
            for error in password_reset_form.errors.values():
                messages.error(request, error)
            return redirect('accounts:auth_recover_account')
    else:
        password_reset_form = PasswordResetForm()
    context = {
        'password_reset_form': password_reset_form
    }
    return render(request, 'recover.html', context)


@require_POST
def header_signin(request):
    """Handle sign-in from header modal across all pages"""
    if request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'error': 'You are already signed in',
            'redirect_url': reverse('core:index')
        })
    
    form = HeaderSignInForm(request.POST)
    
    if form.is_valid():
        email = form.cleaned_data.get('email')
        password = form.cleaned_data.get('password')
        
        try:
            user = User.objects.get(email=email)
            user = authenticate(request, username=user.username, password=password)
            
            if user is not None:
                if user.is_active:
                    login(request, user)
                    user_signed_in.send(sender=None, email=user.email)
                    
                    return JsonResponse({
                        'success': True,
                        'message': 'Successfully signed in!',
                        'redirect_url': reverse('core:index')
                    })
                else:
                    return JsonResponse({
                        'success': False,
                        'error': 'Your account is not active. Please verify your email address.'
                    })
            else:
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid email or password. Please try again.'
                })
                
        except User.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Invalid email or password. Please try again.'
            })
    else:
        # Return form errors
        errors = []
        for field, field_errors in form.errors.items():
            for error in field_errors:
                errors.append(f"{field.title()}: {error}")
        
        return JsonResponse({
            'success': False,
            'error': 'Please correct the following errors: ' + ', '.join(errors)
        })
        
        
################### User Views ##############################
def view_profile(request, user_uuid=None):
    if user_uuid:
        user = get_object_or_404(User, uuid=user_uuid)
        #user_projects = Project.objects.filter(owner=user).order_by('-created_date')
    else:
        user = request.user
        #user_projects = Project.objects.all().order_by('-created_date')

    # Get subscription information
    user_subscription = None
    recent_invoices = []
    payment_methods = []
    """ 
    try:
        user_subscription = UserSubscription.objects.get(user=user, is_active=True)
    except UserSubscription.DoesNotExist:
        user_subscription = None
    
    # Get recent invoices (last 5)
    recent_invoices = SubscriptionInvoice.objects.filter(
        user=user
    ).order_by('-created_date')[:5]
    
    # Get payment transactions for payment methods info
    recent_transactions = PaymentTransaction.objects.filter(
        user=user,
        status='succeeded'
    ).order_by('-created_date')[:3]
    
    # Get real payment methods from Stripe if user has a customer ID
    if hasattr(user, 'stripe_customer_id') and user.stripe_customer_id:
        try:
            from .invoice_service import InvoiceService
            invoice_service = InvoiceService()
            payment_methods = invoice_service.get_customer_payment_methods(user.stripe_customer_id)
        except Exception as e:
            print(f"Error fetching payment methods: {e}")
            payment_methods = []
    
    # Fallback to mock data if no Stripe data available but user has subscription
    if not payment_methods and user_subscription and user_subscription.is_active:
        payment_methods = [
            {
                'last_four': '4242',
                'brand': 'Visa',
                'exp_month': '12',
                'exp_year': '2027',
                'is_default': True
            }
        ]
    """
    user_form = EditUserForm(initial={
        'first_name': user.first_name,
        'last_name': user.last_name,
        'email': user.email,
        'phone_number': user.phone_number,
    })
    user_username_form = UserUsernameForm
    social_media_form = UserSocialMediaForm(initial={
        'linkedin_url': user.linkedin_url,
        'facebook_url': user.facebook_url,
        'twitter_url': user.twitter_url,
        'github_url': user.github_url,
    })
    
    return render(request, 'profile.html', {
        'user': user,
        'user_form': user_form,
        'user_username_form': user_username_form,
        'social_media_form': social_media_form,
        #'user_projects': user_projects,
        #'user_subscription': user_subscription,
        #'recent_invoices': recent_invoices,
        #'recent_transactions': recent_transactions,
        #'payment_methods': payment_methods,
        })
    
    
@require_POST   
def update_user_profile(request):
    if request.method == 'POST':
        user_form = EditUserForm(request.POST, instance=request.user)
        if user_form.is_valid():
            # Get changed fields before saving
            changed_fields = user_form.get_changed_fields()
            
            # Save the form
            user_form.save()
            
            # Provide specific feedback
            if changed_fields:
                # Convert field names to human-readable format
                field_names = []
                for field in changed_fields:
                    if field == 'first_name':
                        field_names.append('First Name')
                    elif field == 'last_name':
                        field_names.append('Last Name')
                    elif field == 'phone_number':
                        field_names.append('Phone Number')
                    else:
                        field_names.append(field.replace('_', ' ').title())
                
                if len(field_names) == 1:
                    messages.success(request, f'{field_names[0]} has been updated successfully.')
                else:
                    field_list = ', '.join(field_names[:-1]) + f' and {field_names[-1]}'
                    messages.success(request, f'{field_list} have been updated successfully.')
            else:
                messages.info(request, 'No changes were made to your profile.')
            
            return redirect('accounts:view_profile')
        else:
            messages.error(request, 'Failed to update user profile. Please check the form for errors.')
    else:
        user_form = EditUserForm(instance=request.user)
    return render(request, 'profile.html', {'user_form': user_form})


def update_user_password(request, user_uuid, token):
    try:
        user = User.objects.get(uuid=user_uuid)
    except User.DoesNotExist:
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if request.method == 'POST':
            new_password_form = PasswordResetNewPasswordForm(request.POST)
            if new_password_form.is_valid():
                new_password = new_password_form.cleaned_data['new_password']
                user.set_password(new_password)  # Set the new password
                user.save()
                # Optional: Automatically log the user in after password reset
                # login(request, user)
                
                # Optional: To keep the user’s session active if already logged in
                # update_session_auth_hash(request, user)
                messages.success(request, 'Your password has been reset successfully. You can now sign in with your new password.')
                
                # Optional: Automatically log the user in after password reset
                # login(request, user)

                return redirect('gendmv:auth_signin')
            else:
                messages.error(request, 'Please correct the errors and try again.')
        else:
            new_password_form = PasswordResetNewPasswordForm()
        return render(request, 'auth/set_password.html', {
            'new_password_form': new_password_form,
            'token': token,
            'user_uuid': user_uuid
        })
    else:
        error_message = 'The reset link is invalid or has expired. Please request a new password reset.'
        
        # Handle AJAX requests for invalid tokens
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'message': error_message,
                'redirect_url': reverse('accounts:auth_recover_account')
            }, status=400)
        
        messages.error(request, error_message)
        return redirect('accounts:auth_recover_account')
    
    
def update_user_profile_image(request):
    if request.method == 'POST':
        user_profile_image_form = UserProfileImageForm(request.POST, request.FILES)
        if user_profile_image_form.is_valid():
            request.user.profile_picture = user_profile_image_form.cleaned_data['profile_picture']
            request.user.save()
            messages.success(request, 'Profile image updated successfully!')
            return redirect('accounts:view_profile')
        else:
            messages.error(request, 'Failed to upload the image. Please try again.')
    user_profile_image_form = UserProfileImageForm()
    return render(request, 'profile.html', {'user_profile_image_form': user_profile_image_form})


def update_user_social_media_profile(request):
    if request.method == 'POST':
        user_social_media_form = UserSocialMediaForm(request.POST)
        if user_social_media_form.is_valid():
            # Extract cleaned data
            linkedin_url = user_social_media_form.cleaned_data.get('linkedin_url')
            facebook_url = user_social_media_form.cleaned_data.get('facebook_url')
            twitter_url = user_social_media_form.cleaned_data.get('twitter_url')
            github_url = user_social_media_form.cleaned_data.get('github_url')

            # Save the form data
            request.user.linkedin_url = linkedin_url
            request.user.facebook_url = facebook_url
            request.user.twitter_url = twitter_url
            request.user.github_url = github_url
            request.user.save()
            messages.success(request, 'Social media profile has been updated successfully.')
            return redirect('accounts:view_profile')  # Redirect to a success page
    else:
        user_social_media_form = UserSocialMediaForm(initial={
            'linkedin_url': request.user.linkedin_url if request.user.linkedin_url else 'https://linkedin.com/in/your-username',
            'facebook_url': request.user.facebook_url if request.user.facebook_url else 'https://facebook.com/your-username',
            'twitter_url': request.user.twitter_url if request.user.twitter_url else 'https://twitter.com/your-username',
            'github_url': request.user.github_url if request.user.github_url else 'https://github.com/your-username',
        })
        messages.error(request, 'Failed to update social media profile.')
    return render(request, 'profile.html', {'user_social_media_form': user_social_media_form})

def generate_email_verification(request):
    """Generate an email verification for the user's email using the token."""
    # Trigger the email sending asynchronously
    current_site = get_current_site(request)
    token = generate_user_token(request.user)
    uid = generate_user_uid(request.user.uuid)
    #send_verification_email.delay(request.user.email, request.user.full_name, uid, token, current_site.domain)

    if request.user is not None and default_token_generator.check_token(request.user, token):
        messages.success(request, 'Please confirm your email by clicking the verification link sent to your inbox.')
        return redirect('accounts:view_profile') 
    else:
        messages.error(request, 'The verification link is invalid or has expired.')
        return redirect('accounts:auth_signin')


def auth_email_verification(request, uidb64, token):
    """Verify the user's email using the token."""
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(uuid=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        # If the token is valid, activate the user account
        user.is_email_verified = True
        user.save()
        messages.success(request, 'Your email has been verified successfully.')
        return redirect('accounts:auth_signin') 
    else:
        messages.error(request, 'The verification link is invalid or has expired.')
        return redirect('accounts:auth_signin')
    

def auth_password_reset_verification(request, uidb64, token):
    """Verify the user's password reset link using the token."""
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(uuid=uid)
        
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        # If the token is valid, redirect the user to password reset
        messages.success(request, 'Your email has been verified. Please create a new password.')
        return redirect('accounts:update_user_password', user_uuid=user.uuid, token=token)
    else:
        messages.error(request, 'The verification link is invalid or has expired.')
        return redirect('accounts:auth_recover_account')
################### End User Views ##############################
