# Django core imports
from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.sites.shortcuts import get_current_site
from django.core.cache import cache
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy, reverse
from django.utils import timezone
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
from .forms import SignUpForm, SignInForm, PasswordResetForm, HeaderSignInForm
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
            'redirect_url': reverse('core:dashboard')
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