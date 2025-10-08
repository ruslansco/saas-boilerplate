from django.urls import path
from django.contrib.auth.decorators import login_required

from .views import (GoogleLoginCallbackView, GoogleLoginRedirectView, signin_header, signup, signin, signout, password_reset_request, profile_view,
    profile_update, profile_social_update, profile_image_update, email_verification_send, preferences_update,
    password_reset_confirm, email_verify, password_reset_verify, password_change
)

app_name = "accounts"

urlpatterns = [
    # Google OAuth
    path("oauth/callback/", GoogleLoginCallbackView.as_view(), name="google_oauth_callback"),
    path('oauth/redirect/', GoogleLoginRedirectView.as_view(), name='google_oauth_redirect'),

    # Authentication
    path('auth/signin/header/', signin_header, name='signin_header'),
    path('auth/signup/', signup, name='signup'),
    path('auth/signin/', signin, name='signin'),
    path('auth/signout/', login_required(signout), name='signout'),
    path('auth/password-reset/', password_reset_request, name='password_reset_request'),
    path('auth/password-reset/<uuid:user_uuid>/<token>/', password_reset_confirm, name='password_reset_confirm'),
    path('auth/email-verify/<str:uidb64>/<token>/', email_verify, name='email_verify'),
    path('auth/password-reset-verify/<str:uidb64>/<token>/', password_reset_verify, name='password_reset_verify'),
    
    # User Profile
    path('profile/', login_required(profile_view), name='profile_view'),
    path('profile/<uuid:user_uuid>/', login_required(profile_view), name='profile_view_detail'),
    path('profile/update/', login_required(profile_update), name='profile_update'),
    path('profile/social/', login_required(profile_social_update), name='profile_social_update'),
    path('profile/image/', login_required(profile_image_update), name='profile_image_update'),
    path('profile/preferences/', login_required(preferences_update), name='preferences_update'),
    path('profile/password/', login_required(password_change), name='password_change'),
    path('profile/email-verify/', login_required(email_verification_send), name='email_verification_send'),

]