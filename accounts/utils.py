from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
import string
import random
import logging

# Import email task functions
try:
    from communications.tasks import (
        send_verification_email,
        _send_verification_email_core
    )
    from django.contrib.sites.shortcuts import get_current_site
    EMAIL_SERVICE_AVAILABLE = True
except ImportError as e:
    EMAIL_SERVICE_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning(f"Email service not available - emails will not be sent: {str(e)}")


def get_client_ip(request):
    """Get the client's IP address from the request."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def generate_username(first_name, last_name):
    # Remove any leading or trailing whitespace
    first_name = first_name.strip()
    last_name = last_name.strip()

    # Convert first and last name to lowercase
    first_name = first_name.lower()
    last_name = last_name.lower()

    # Remove any non-alphanumeric characters from the names
    allowed_chars = string.ascii_lowercase + string.digits
    first_name = ''.join(c for c in first_name if c.isalnum())
    last_name = ''.join(c for c in last_name if c.isalnum())

    # Combine the first and last name with an underscore
    username = first_name + '_' + last_name + '_'

    # Add a random string of characters at the end of the username to make it unique
    random_chars = ''.join(random.choices(allowed_chars, k=4))
    username += random_chars
    return username


def generate_user_token(user):
    return default_token_generator.make_token(user)  # Generate token

def generate_user_uid(user_uuid):
    return urlsafe_base64_encode(force_bytes(user_uuid)),
