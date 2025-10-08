from django.contrib.sites.shortcuts import get_current_site
from django.contrib.sites.models import Site
from django.conf import settings
from django.core.cache import cache

from accounts.utils import get_client_ip


def app_context_processor(request):
    """
    Returns app name and domain for use in templates.
    """
    return {
        'APP_NAME': settings.APP_NAME,
        'APP_DOMAIN': settings.APP_DOMAIN,
        'APP_TITLE': settings.APP_TITLE,
        'APP_VERSION': settings.APP_VERSION,
    }
    
def google_analytics_context_processor(request):
    """
    Returns analytics and CAPTCHA keys, and checks if the environment is localhost.
    """

    try:
        current_site = get_current_site(request)
        hostname = current_site.domain
    except Site.DoesNotExist:
        # Fallback to request host if no site exists
        hostname = request.get_host()
    
    # Define localhost identifiers and production domains
    localhost_hosts = ['localhost', 'localhost:8000', '127.0.0.1', '::1']
    is_localhost = hostname in localhost_hosts or hostname.startswith('localhost:')

    # Checking against a production domain or environment variable
    production_domains = ['']
    is_production = hostname in production_domains
    
    # Security tracking for captcha requirement
    client_ip = get_client_ip(request)
    current_path = request.path
    
    # Determine captcha requirements based on current page and security tracking
    captcha_required = False
    # Never show captcha on localhost or in debug mode
    if not settings.DEBUG and not is_localhost:
        if 'signin' in current_path:
            session_attempts = request.session.get('signin_attempts', 0)
            ip_attempts = cache.get(f'failed_signin_{client_ip}', 0)
            captcha_required = session_attempts >= 2 or ip_attempts >= 3
        elif 'signup' in current_path:
            # Always show captcha for signup in production since form validation requires it
            captcha_required = True
        elif 'recover' in current_path:
            session_attempts = request.session.get('recover_attempts', 0)
            ip_attempts = cache.get(f'failed_recover_{client_ip}', 0)
            captcha_required = session_attempts >= 1 or ip_attempts >= 2
    
    return {
        'google_captcha_site_key': settings.GOOGLE_RECAPTCHA_SITE_KEY if settings.GOOGLE_RECAPTCHA_SITE_KEY else None,
        #'google_maps_site_key': settings.GOOGLE_MAPS_API_KEY,
        'is_localhost': is_localhost,
        'is_production': is_production,
        'captcha_required': captcha_required,
        'client_ip_hash': hash(client_ip) if client_ip else None,  # For debugging without exposing real IP
    }