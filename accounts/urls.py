from django.urls import path
from django.contrib.auth.decorators import login_required

from .views import GoogleLoginApi, GoogleLoginRedirectApi, header_signin, auth_signup, auth_signin, auth_signout, auth_recover_account
#, update_user_password, auth_email_verification, auth_password_reset_verification

app_name = "accounts"

urlpatterns = [
    # Google OAuth
    path("oauth2callback/", GoogleLoginApi.as_view(), name="callback-raw"),
    path('redirect/', GoogleLoginRedirectApi.as_view(), name='redirect-raw'),

    # Authentication
    path('auth/signin/header/', header_signin, name='header_signin'),
    path('auth/signup/', auth_signup, name='auth_signup'),
    path('auth/signin/', auth_signin, name='auth_signin'),
    path('auth/signout/', login_required(auth_signout), name='auth_signout'),
    path('auth/recover/', auth_recover_account, name='auth_recover_account'),
    #path('auth/password-reset/<uuid:user_uuid>/<token>/', update_user_password, name='update_user_password'),
    #path('auth/verify/<str:uidb64>/<token>/', auth_email_verification, name='auth_email_verification'),
    #path('auth/reset-verify/<str:uidb64>/<token>/', auth_password_reset_verification, name='auth_password_reset_verification'),

]