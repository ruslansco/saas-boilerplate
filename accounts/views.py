# Django core imports
from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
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
    UserProfileImageForm, UserSocialMediaForm, PasswordResetNewPasswordForm, UserPreferencesForm
)
from .signals import user_signed_in

from communications.tasks import (
    send_verification_email, send_password_reset_email, send_welcome_email,
    _send_verification_email_core, _send_password_reset_email_core, _send_welcome_email_core,
    send_password_changed_email, _send_password_changed_email_core, 
    send_new_login_alert_email, _send_new_login_alert_email_core,
    send_email_changed_email, _send_email_changed_email_core
)

logger = logging.getLogger(__name__)


# Helper functions to reduce code duplication
def send_email_with_fallback(task_func, core_func, *args, **kwargs):
    """
    Helper function to send emails with Celery fallback.
    Tries Celery first, falls back to synchronous sending if Celery fails.
    """
    try:
        print("Attempting to send email via Celery...")
        print(f"Positional args: {args}")
        print(f"Keyword args: {kwargs}")
        # Try to use Celery for asynchronous email sending
        task_result = task_func.delay(*args, **kwargs)
        logger.info(f"Email queued successfully via Celery (Task ID: {task_result.id})")
        return True
        
    except Exception as celery_error:
        # Log the specific Celery error for debugging
        logger.warning(f"Celery unavailable for email sending: {type(celery_error).__name__}: {str(celery_error)}")
        
        try:
            # Call the core function directly (synchronously)
            result = core_func(*args, **kwargs)
            if result:
                logger.info("Email sent successfully via synchronous fallback")
            else:
                logger.error("Email sending failed even with synchronous fallback")
            return result
        except Exception as sync_error:
            logger.error(f"Synchronous email sending also failed: {str(sync_error)}")
            return False
        
        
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
class GoogleLoginRedirectView(View):
    def get(self, request, *args, **kwargs):
        google_login_flow = GoogleRawLoginFlowService()
        authorization_url, state = google_login_flow.get_authorization_url(request)
        request.session["google_oauth2_state"] = state
        return redirect(authorization_url)


class GoogleLoginCallbackView(View):
    class InputValidationForm(forms.Form):
        code = forms.CharField(required=False)
        error = forms.CharField(required=False)
        state = forms.CharField(required=False)

    def get(self, request, *args, **kwargs):
        input_form = self.InputValidationForm(data=request.GET)

        if not input_form.is_valid():
            messages.error(request, "Invalid request parameters.")
            return redirect("accounts:signin")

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
            return redirect("accounts:signin")

        if code is None or state is None:
            messages.error(request, "Google sign-in failed. Please try again.")
            logger.warning(f"Missing code or state in Google OAuth callback. IP: {get_client_ip(request)}")
            return redirect("accounts:signin")
        
        session_state = request.session.get("google_oauth2_state")
        if session_state is None:
            messages.error(request, "Google sign-in session expired. Please try again.")
            logger.warning(f"Missing session state for Google OAuth. IP: {get_client_ip(request)}")
            return redirect("accounts:signin")

        del request.session["google_oauth2_state"]

        if state != session_state:   
            messages.error(request, "Google sign-in security check failed. Please try again.")
            logger.warning(f"State mismatch in Google OAuth. Expected: {session_state}, Got: {state}. IP: {get_client_ip(request)}")
            return redirect("accounts:signin")
        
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
                return redirect("accounts:signin")
            
            user, created = User.objects.get_or_create(email=user_email)
            if created:
                print("New user created via Google OAuth")
                user.first_name = user_info.get('given_name', '')
                user.last_name = user_info.get('family_name', '')
                user.full_name = user_info.get('name', f"{user.first_name} {user.last_name}".strip())
                user.is_email_verified = True  # Google accounts are pre-verified
                user.username = generate_username(user.first_name, user.last_name)
                
                # Import Google profile picture
                if user_info.get('picture'):
                    user.import_google_profile_image(user_info['picture'])
                
                user.save()
                print("User information updated via Google OAuth")
                
                # Send welcome email for new Google users
                current_site = get_current_site(request)
                current_domain = settings.APP_DOMAIN
                send_email_with_fallback(
                    send_welcome_email,
                    _send_welcome_email_core,
                    user.email, user.full_name, current_domain
                )
                print("Welcome email sent to new user via Google OAuth")
                
                # Also send verification email for new Google users (though they're pre-verified)
                # This provides them with account setup information and links
                uid = generate_user_uid(user)
                token = generate_user_token(user)
                send_email_with_fallback(
                    send_verification_email,
                    _send_verification_email_core,
                    user.email, user.full_name, uid, token, current_domain
                )
                print("Verification/setup email sent to new user via Google OAuth")
                
                messages.success(request, f'Welcome! Your Google account has been linked successfully. Check your email for account setup information.')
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
                return redirect("accounts:signin")

        except Exception as e:
            messages.error(request, "Google sign-in failed. Please try again or use email/password.")
            logger.error(f"Google OAuth error: {str(e)} for IP: {get_client_ip(request)}")
            return redirect("accounts:signin")

#################### Standard Auth Views #######################
def signup(request):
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
                # Trigger the email sending asynchronously with fallback
                current_site = get_current_site(request)
                current_domain = settings.APP_DOMAIN
                token = generate_user_token(user)
                uid = generate_user_uid(user.uuid)
                send_email_with_fallback(
                    send_verification_email,
                    _send_verification_email_core,
                    user.email, user.full_name, uid, token, current_site.domain
                )
                
                # Reset security tracking on successful signup
                reset_security_tracking(request, 'signup')
                
                login(request, user)
                success_message = 'Your account has been successfully created.'
                messages.success(request, success_message)
                return redirect('core:index')
            else:
                error_message = 'User creation failed. Please try again.'
                messages.error(request, error_message)
                return render(request, 'signup.html', {'sign_up_form': form})
        else:
            # Track failed attempts
            track_failed_attempts(request, 'signup')
            
            # Display form errors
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


def signin(request):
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
                    return redirect('core:index')
                else:
                    # Track failed attempts
                    client_ip = get_client_ip(request)
                    session_attempts = request.session.get('signin_attempts', 0) + 1
                    request.session['signin_attempts'] = session_attempts
                    failed_attempts = cache.get(f'failed_signin_{client_ip}', 0) + 1
                    cache.set(f'failed_signin_{client_ip}', failed_attempts, 3600)  # 1 hour
                    
                    messages.error(request, "Invalid credentials.")
                    return render(request, 'signin.html', {'sign_in_form': form})
            except User.DoesNotExist:
                # Track failed attempts
                client_ip = get_client_ip(request)
                session_attempts = request.session.get('signin_attempts', 0) + 1
                request.session['signin_attempts'] = session_attempts
                failed_attempts = cache.get(f'failed_signin_{client_ip}', 0) + 1
                cache.set(f'failed_signin_{client_ip}', failed_attempts, 3600)  # 1 hour
                
                messages.error(request, "Invalid credentials.")
                return render(request, 'signin.html', {'sign_in_form': form})
        else:
            # Track failed attempts for form validation errors
            session_attempts = request.session.get('signin_attempts', 0) + 1
            request.session['signin_attempts'] = session_attempts
            
            # Display form errors
            for field, errors in form.errors.items():
                for error in errors:
                    if field == '__all__':
                        messages.error(request, error)
                    else:
                        messages.error(request, f"{field.title()}: {error}")
            
            return render(request, 'signin.html', {'sign_in_form': form})
    else:
        form = SignInForm()
    
    context = {
        'sign_in_form': form,
    }
    return render(request, 'signin.html', context)


def signout(request):
    logout(request)
    messages.success(request, 'Successfully logged out')
    return redirect('core:index')

def password_reset_request(request):
    if request.method == 'POST':
        password_reset_form = PasswordResetForm(request.POST)
        if password_reset_form.is_valid():
            email = password_reset_form.cleaned_data['email']
            try:
                user = User.objects.get(email=email)
                current_site = get_current_site(request)
                current_domain = settings.APP_DOMAIN
                token = generate_user_token(user)
                uid = generate_user_uid(user.uuid)
                
                if user.is_email_verified:
                    # Send password reset email for verified accounts
                    send_email_with_fallback(
                        send_password_reset_email,
                        _send_password_reset_email_core,
                        user.email, user.full_name, uid, token, current_domain
                    )
                    messages.success(request, 'A password reset link has been sent to your email address.')
                    return redirect('accounts:signin')
                else:
                    # For unverified accounts, send verification email instead
                    send_email_with_fallback(
                        send_verification_email,
                        _send_verification_email_core,
                        user.email, user.full_name, uid, token, current_site.domain
                    )
                    messages.info(request, 'Your account needs email verification first. We\'ve sent a verification link to your email address.')
                    return redirect('accounts:signin')

            except User.DoesNotExist:
                logger.warning(f"Password reset requested for non-existent email: {email}")
                messages.error(request, 'Unable to recover account. Please check your email and try again.')
                # Return to the same page with the error message and preserve form data
                return render(request, 'recover.html', {
                    'password_reset_form': password_reset_form
                })
        else:
            # Form validation failed - display errors and preserve form data
            for field, errors in password_reset_form.errors.items():
                for error in errors:
                    messages.error(request, error)
            return render(request, 'recover.html', {
                'password_reset_form': password_reset_form
            })
    else:
        password_reset_form = PasswordResetForm()
    
    context = {
        'password_reset_form': password_reset_form
    }
    return render(request, 'recover.html', context)


@require_POST
def signin_header(request):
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
def profile_view(request, user_uuid=None):
    from .models import IPAddress, AuditLog
    
    if user_uuid:
        user = get_object_or_404(User, uuid=user_uuid)
    else:
        user = request.user
    
    # Essential forms
    user_profile_image_form = UserProfileImageForm()
    user_form = EditUserForm(instance=user)
    social_media_form = UserSocialMediaForm(initial={
        'linkedin_url': user.linkedin_url,
        'twitter_url': user.twitter_url,
        'github_url': user.github_url,
    })
    
    # Security data (last 5 logins to keep it simple)
    recent_ips = IPAddress.objects.filter(user=user).order_by('-created_date')[:5]
    
    # Suspicious IPs
    suspicious_ips = [ip for ip in recent_ips if ip.is_suspicious]
    
    # Recent security events from audit log (last 5)
    security_events = AuditLog.objects.filter(
        user=user,
        action__in=['user.login', 'user.logout', 'user.password_change', 'user.email_change']
    ).order_by('-created_date')[:5]
    
    return render(request, 'profile.html', {
        'user': user,
        'user_form': user_form,
        'social_media_form': social_media_form,
        'user_profile_image_form': user_profile_image_form,
        'recent_ips': recent_ips,
        'suspicious_ips': suspicious_ips,
        'security_events': security_events,
        })
    
    
@require_POST   
def profile_update(request):
    if request.method == 'POST':
        user_form = EditUserForm(request.POST, instance=request.user)
        if user_form.is_valid():
            # Get changed fields before saving
            changed_fields = user_form.get_changed_fields()
            
            # Check if email was changed and store old email
            old_email = None
            if 'email' in changed_fields:
                old_email = request.user.email
            
            # Save the form
            user_form.save()
            
            # Send email change notification if email was changed
            if old_email and old_email != request.user.email:
                current_site = get_current_site(request)
                current_domain = settings.APP_DOMAIN
                client_ip = get_client_ip(request)
                user_agent = request.META.get('HTTP_USER_AGENT', 'Unknown')
                
                send_email_with_fallback(
                    send_email_changed_email,
                    _send_email_changed_email_core,
                    old_email, request.user.email, request.user.full_name, 
                    current_domain, client_ip, user_agent, None
                )
            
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
            
            return redirect('accounts:profile_view')
        else:
            messages.error(request, 'Failed to update user profile. Please check the form for errors.')
    else:
        user_form = EditUserForm(instance=request.user)
    return render(request, 'profile.html', {'user_form': user_form})


def password_reset_confirm(request, user_uuid, token):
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
                                
                # Send password changed confirmation email
                current_site = get_current_site(request)
                current_domain = settings.APP_DOMAIN
                client_ip = get_client_ip(request)
                user_agent = request.META.get('HTTP_USER_AGENT', 'Unknown')
                
                send_email_with_fallback(
                    send_password_changed_email,
                    _send_password_changed_email_core,
                    user.email, user.full_name, current_domain, client_ip, user_agent, None
                )
                
                # Optional: To keep the user’s session active if already logged in
                # update_session_auth_hash(request, user)
                messages.success(request, 'Your password has been reset successfully. You can now sign in with your new password.')
                
                # Optional: Automatically log the user in after password reset
                # login(request, user)

                return redirect('accounts:signin')
            else:
                messages.error(request, 'Please correct the errors and try again.')
        else:
            new_password_form = PasswordResetNewPasswordForm()
        return render(request, 'set_password.html', {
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
                'redirect_url': reverse('accounts:password_reset_request')
            }, status=400)
        
        messages.error(request, error_message)
        return redirect('accounts:password_reset_request')
    
    
def profile_image_update(request):
    if request.method == 'POST':
        user_profile_image_form = UserProfileImageForm(request.POST, request.FILES)
        if user_profile_image_form.is_valid():
            try:
                uploaded_file = user_profile_image_form.cleaned_data['profile_picture']
                logger.info(f"User {request.user.email} uploading profile picture: {uploaded_file.name}")
                
                request.user.profile_picture = uploaded_file
                request.user.save()
                
                # Log the saved file path for debugging
                logger.info(f"Profile picture saved to: {request.user.profile_picture.name}")
                
                messages.success(request, 'Profile image updated successfully!')
                return redirect('accounts:profile_view')
            except Exception as e:
                logger.error(f"Error uploading profile picture for {request.user.email}: {str(e)}")
                messages.error(request, f'Failed to upload the image: {str(e)}')
        else:
            logger.warning(f"Invalid profile image form for {request.user.email}: {user_profile_image_form.errors}")
            messages.error(request, 'Failed to upload the image. Please try again.')
    user_profile_image_form = UserProfileImageForm()
    return render(request, 'profile.html', {'user_profile_image_form': user_profile_image_form})



def profile_social_update(request):
    if request.method == 'POST':
        # Extract form data
        linkedin_url = request.POST.get('linkedin_url', '')
        twitter_url = request.POST.get('twitter_url', '')
        github_url = request.POST.get('github_url', '')

        # Save the form data
        request.user.linkedin_url = linkedin_url
        request.user.twitter_url = twitter_url
        request.user.github_url = github_url
        request.user.save()
        messages.success(request, 'Social media links updated successfully.')
        return redirect('accounts:profile_view')
    else:
        messages.error(request, 'Failed to update social media profile.')
    return redirect('accounts:profile_view')


@require_POST
def preferences_update(request):
    from .models import UserPreferences

    user_preferences, _ = UserPreferences.objects.get_or_create(user=request.user)
    preferences_form = UserPreferencesForm(request.POST, instance=user_preferences)

    if preferences_form.is_valid():
        preferences_form.save()
        messages.success(request, 'Preferences updated successfully.')
    else:
        for field, errors in preferences_form.errors.items():
            for error in errors:
                if field == '__all__':
                    messages.error(request, error)
                else:
                    messages.error(request, f"{field.replace('_', ' ').title()}: {error}")

    return redirect('accounts:profile_view')

def email_verification_send(request):
    """Generate an email verification for the user's email using the token."""
    # Trigger the email sending asynchronously with fallback
    current_site = get_current_site(request)
    current_domain = settings.APP_DOMAIN
    token = generate_user_token(request.user)
    uid = generate_user_uid(request.user.uuid)
    
    send_email_with_fallback(
        send_verification_email, 
        _send_verification_email_core,
        request.user.email, request.user.full_name, uid, token, current_domain
    )

    if request.user is not None and default_token_generator.check_token(request.user, token):
        messages.success(request, 'Please confirm your email by clicking the verification link sent to your inbox.')
        return redirect('accounts:profile_view') 
    else:
        messages.error(request, 'The verification link is invalid or has expired.')
        return redirect('accounts:signin')



def email_verify(request, uidb64, token):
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
        return redirect('accounts:signin') 
    else:
        messages.error(request, 'The verification link is invalid or has expired.')
        return redirect('accounts:signin')
    

def password_reset_verify(request, uidb64, token):
    """Verify the user's password reset link using the token."""
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(uuid=uid)
        
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        # If the token is valid, redirect the user to password reset
        messages.success(request, 'Your email has been verified. Please create a new password.')
        return redirect('accounts:password_reset_confirm', user_uuid=user.uuid, token=token)
    else:
        messages.error(request, 'The verification link is invalid or has expired.')
        return redirect('accounts:password_reset_request')
################### End User Views ##############################

def password_change(request):
    """
    View for authenticated users to change their password.
    Requires current password verification and sends email notification.
    """
    from .forms import ChangePasswordForm
    
    if request.method == 'POST':
        form = ChangePasswordForm(request.POST, user=request.user)
        
        if form.is_valid():
            try:
                # Save the new password
                form.save()
                
                # Log the password change
                logger.info(f"Password changed successfully for user {request.user.email}")
                
                # Send password changed notification email
                send_email_with_fallback(
                    send_password_changed_email,
                    _send_password_changed_email_core,
                    request.user.email,
                    request.user.display_name,
                    settings.APP_NAME
                )
                
                # Update session auth hash to keep current session active
                from django.contrib.auth import update_session_auth_hash
                update_session_auth_hash(request, request.user)
                
                # Handle AJAX request
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': True,
                        'message': 'Password changed successfully! A confirmation email has been sent.'
                    })
                
                messages.success(request, 'Password changed successfully! A confirmation email has been sent.')
                return redirect('accounts:profile_view')
                
            except Exception as e:
                logger.error(f"Error changing password for user {request.user.email}: {str(e)}")
                
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'message': 'An error occurred while changing your password. Please try again.'
                    }, status=500)
                
                messages.error(request, 'An error occurred while changing your password. Please try again.')
        else:
            # Handle form errors
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                errors = {}
                for field, error_list in form.errors.items():
                    errors[field] = error_list[0] if error_list else 'Invalid value'
                
                return JsonResponse({
                    'success': False,
                    'message': 'Please correct the errors below.',
                    'errors': errors
                }, status=400)
            
            # Show error messages in regular form submission
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field.replace('_', ' ').title()}: {error}")
    else:
        form = ChangePasswordForm(user=request.user)
    
    context = {
        'form': form,
        'page_title': 'Change Password'
    }
    
    return render(request, 'change_password.html', context)
