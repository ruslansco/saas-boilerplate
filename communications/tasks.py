from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone
import logging

from celery import shared_task

from conf import settings

logger = logging.getLogger(__name__)

################### EMAIL CONTEXT HELPER #####################

def get_email_context():
    """
    Returns context processor variables for email templates.
    Since email templates don't have access to request context processors,
    we need to manually add these variables.
    """
    return {
        'APP_NAME': settings.APP_NAME,
        'APP_DOMAIN': settings.APP_DOMAIN,
        'APP_TITLE': settings.APP_TITLE,
        'APP_VERSION': settings.APP_VERSION,
    }

################### EMAIL LOGGING HELPER #####################

def log_email_sent(email_type, user_email, user_full_name, subject, status='sent', error_message=None):
    """Log sent emails for admin tracking"""
    try:
        from .models import EmailLog
        from accounts.models import User
        
        # Find the user
        try:
            user = User.objects.get(email=user_email)
        except User.DoesNotExist:
            logger.warning(f"User not found for email logging: {user_email}")
            return
        
        # Create email log
        EmailLog.objects.create(
            email_type=email_type,
            recipient=user,
            to_email=user_email,
            to_name=user_full_name,
            subject=subject,
            status=status,
            error_message=error_message
        )
        logger.info(f"Email log created: {email_type} to {user_email}")
        
    except Exception as e:
        logger.error(f"Failed to log email: {str(e)}")

################### TEST TASKS #####################

@shared_task
def test_celery_connection():
    """Test task to verify Celery is working properly."""
    logger.info("Celery test task executed successfully!")
    return "Celery is working!"

################### CORE EMAIL FUNCTIONS ##################### 
def _send_verification_email_core(user_email, user_full_name, uid, token, domain):
    """Core logic for sending verification email."""
    try:
        mail_subject = ''
        
        # Split full name into first and last name
        name_parts = user_full_name.strip().split(' ', 1)
        first_name = name_parts[0] if name_parts else ''
        last_name = name_parts[1] if len(name_parts) > 1 else ''
        
        # Construct verification URL
        verification_url = f"https://{domain}/auth/verify/{uid}/{token}/"
        
        # Create a mock user object for template context
        from datetime import datetime
        user_context = {
            'first_name': first_name,
            'last_name': last_name,
            'email': user_email,
            'date_joined': datetime.now(),
        }

        # Render the HTML content for the email
        context = {
            'user': user_context,
            'user_full_name': user_full_name,
            'verification_url': verification_url,
            'domain': domain,
            'uid': uid,
            'token': token,
        }
        # Add context processor variables
        context.update(get_email_context())
        
        html_content = render_to_string('emails/verification.html', context)

        # Use EmailMultiAlternatives for sending HTML email
        email = EmailMultiAlternatives(
            subject=mail_subject,
            body=html_content,  # Plain text body (optional, can also be left empty)
            to=[user_email]
        )

        # Attach the HTML content
        email.attach_alternative(html_content, "text/html")
        
        # Send the email
        email.send()  # django-anymail will handle sending via SendGrid
        logger.info(f"Verification email sent to {user_email}")
        
        # Log the email for admin tracking
        log_email_sent('email_verification', user_email, user_full_name, mail_subject)
        
        return True
    except Exception as e:
        error_msg = f"Failed to send verification email to {user_email}: {str(e)}"
        logger.error(error_msg)
        
        # Log the failed email
        log_email_sent('email_verification', user_email, user_full_name, mail_subject, status='failed', error_message=str(e))
        
        return False


def _send_password_reset_email_core(user_email, user_full_name, uid, token, domain):
    """Core logic for sending password reset email."""
    try:
        mail_subject = 'Reset your password'
        
        # Split full name into first and last name
        name_parts = user_full_name.strip().split(' ', 1)
        first_name = name_parts[0] if name_parts else ''
        last_name = name_parts[1] if len(name_parts) > 1 else ''
        
        # Construct reset URL (assuming similar pattern to verification)
        reset_url = f"https://{domain}/auth/reset-verify/{uid}/{token}/"
        
        # Create a mock user object for template context
        from datetime import datetime
        user_context = {
            'first_name': first_name,
            'last_name': last_name,
            'email': user_email,
        }

        # Render the HTML content for the email
        context = {
            'user': user_context,
            'user_full_name': user_full_name,
            'reset_url': reset_url,
            'reset_time': datetime.now(),
            'domain': domain,
            'uid': uid,
            'token': token,
        }
        # Add context processor variables
        context.update(get_email_context())
        
        html_content = render_to_string('emails/password_reset.html', context)

        # Use EmailMultiAlternatives for sending HTML email
        email = EmailMultiAlternatives(
            subject=mail_subject,
            body=html_content,  # Plain text body (optional, can also be left empty)
            to=[user_email]
        )

        # Attach the HTML content
        email.attach_alternative(html_content, "text/html")
        
        # Send the email
        email.send()
        logger.info(f"Password reset email sent to {user_email}")
        
        # Log the email for admin tracking
        log_email_sent('password_reset', user_email, user_full_name, mail_subject)
        
        return True
    except Exception as e:
        error_msg = f"Failed to send password reset email to {user_email}: {str(e)}"
        logger.error(error_msg)
        
        # Log the failed email
        log_email_sent('password_reset', user_email, user_full_name, mail_subject, status='failed', error_message=str(e))
        
        return False


def _send_welcome_email_core(user_email, user_full_name, domain):
    """Core function to send welcome email."""
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.get(email=user_email)

        subject = f"Welcome to {settings.APP_NAME} - Let's Get Started!"

        # Template context for welcome email
        context = {
            'user': user,
            'login_url': f'http://{domain}/accounts/signin/',
            'help_url': f'http://{domain}/help/',
        }
        # Add context processor variables
        context.update(get_email_context())
        
        # Render email templates
        html_content = render_to_string('emails/welcome.html', context)
        text_content = f"""
        Welcome to {settings.APP_NAME}!
        
        Hi {user.first_name},

        Welcome to {settings.APP_NAME}! We're thrilled to have you join our community.

        Your account has been successfully created and you're ready to get started!
        
        Get Started: http://{domain}/accounts/signin/
        
        Best regards,
        The {settings.APP_NAME} Team
        """
        
        # Create and send email
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            to=[user_email]
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        
        # Log successful email
        log_email_sent('welcome', user_email, user_full_name, subject, status='success')
        
        logger.info(f"Welcome email sent successfully to {user_email}")
        return True
        
    except Exception as e:
        error_msg = f"Failed to send welcome email to {user_email}: {str(e)}"
        logger.error(error_msg)
        
        # Log the failed email
        log_email_sent('welcome', user_email, user_full_name, subject, status='failed', error_message=str(e))
        
        return False


def _send_password_changed_email_core(user_email, user_full_name, domain, ip_address=None, user_agent=None, location=None):
    """Core function to send password changed confirmation email."""
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.get(email=user_email)
        
        subject = "Password Changed Successfully - Security Confirmation"
        
        # Template context for password changed email
        context = {
            'user': user,
            'changed_at': timezone.now(),
            'ip_address': ip_address,
            'user_agent': user_agent,
            'location': location,
            'reset_password_url': f'http://{domain}/accounts/password-reset/',
            'login_url': f'http://{domain}/accounts/signin/',
            'account_security_url': f'http://{domain}/accounts/security/',
            'help_url': f'http://{domain}/help/security/',
        }
        # Add context processor variables
        context.update(get_email_context())
        
        # Render email templates
        html_content = render_to_string('emails/password_changed.html', context)
        text_content = f"""
        Password Changed Successfully
        
        Hi {user.first_name},
        
        Your account password has been successfully changed.
        
        Change Details:
        - Date: {timezone.now().strftime('%B %d, %Y at %I:%M %p')}
        - IP: {ip_address or 'Unknown'}
        - Location: {location.get('city', 'Unknown') if location else 'Unknown'}
        
        If you didn't make this change, please reset your password immediately:
        http://{domain}/accounts/password-reset/
        
        Best regards,
        The {settings.APP_NAME} Security Team
        """
        
        # Create and send email
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            to=[user_email]
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        
        # Log successful email
        log_email_sent('password_changed', user_email, user_full_name, subject, status='success')
        
        logger.info(f"Password changed email sent successfully to {user_email}")
        return True
        
    except Exception as e:
        error_msg = f"Failed to send password changed email to {user_email}: {str(e)}"
        logger.error(error_msg)
        
        # Log the failed email
        log_email_sent('password_changed', user_email, user_full_name, subject, status='failed', error_message=str(e))
        
        return False


def _send_new_login_alert_email_core(user_email, user_full_name, domain, ip_address=None, user_agent=None, location=None, login_time=None):
    """Core function to send new login alert email."""
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.get(email=user_email)
        
        subject = "New Login Detected - Security Alert"
        
        # Template context for new login alert email
        context = {
            'user': user,
            'login_time': login_time or timezone.now(),
            'ip_address': ip_address,
            'user_agent': user_agent,
            'location': location,
            'operating_system': 'Unknown',  # Can be parsed from user_agent if needed
            'account_activity_url': f'http://{domain}/accounts/activity/',
            'reset_password_url': f'http://{domain}/accounts/password-reset/',
            'security_settings_url': f'http://{domain}/accounts/security/',
            'activity_log_url': f'http://{domain}/accounts/activity-log/',
            'enable_2fa_url': f'http://{domain}/accounts/security/two-factor/',
            'security_help_url': f'http://{domain}/help/security/',
        }
        # Add context processor variables
        context.update(get_email_context())
        
        # Render email templates
        html_content = render_to_string('emails/new_login_alert.html', context)
        text_content = f"""
        New Login Detected - Security Alert
        
        Hi {user.first_name},
        
        We detected a new login to your account from a location we haven't seen before.
        
        Login Details:
        - Time: {(login_time or timezone.now()).strftime('%B %d, %Y at %I:%M %p')}
        - IP: {ip_address or 'Unknown'}
        - Location: {location.get('city', 'Unknown') if location else 'Unknown'}
        
        If this was you, you can ignore this email.
        
        If this wasn't you, secure your account immediately:
        http://{domain}/accounts/password-reset/
        
        Stay secure,
        The {settings.APP_NAME} Security Team
        """
        
        # Create and send email
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            to=[user_email]
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        
        # Log successful email
        log_email_sent('new_login_alert', user_email, user_full_name, subject, status='success')
        
        logger.info(f"New login alert email sent successfully to {user_email}")
        return True
        
    except Exception as e:
        error_msg = f"Failed to send new login alert email to {user_email}: {str(e)}"
        logger.error(error_msg)
        
        # Log the failed email
        log_email_sent('new_login_alert', user_email, user_full_name, subject, status='failed', error_message=str(e))
        
        return False


def _send_email_changed_email_core(old_email, new_email, user_full_name, domain, ip_address=None, user_agent=None, location=None):
    """Core function to send email changed confirmation (sent to both old and new email)."""
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.get(email=new_email)  # User now has the new email
        
        subject = "Email Address Changed - Security Confirmation"
        
        # Template context for email changed confirmation
        context = {
            'user': user,
            'old_email': old_email,
            'new_email': new_email,
            'changed_at': timezone.now(),
            'ip_address': ip_address,
            'user_agent': user_agent,
            'location': location,
            'login_url': f'http://{domain}/accounts/signin/',
            'emergency_access_url': f'http://{domain}/accounts/emergency-access/',
            'account_settings_url': f'http://{domain}/accounts/settings/',
            'security_settings_url': f'http://{domain}/accounts/security/',
            'enable_2fa_url': f'http://{domain}/accounts/security/two-factor/',
            'help_url': f'http://{domain}/help/',
        }
        # Add context processor variables
        context.update(get_email_context())
        
        # Render email templates
        html_content = render_to_string('emails/email_changed.html', context)
        text_content = f"""
        Email Address Changed - Security Confirmation
        
        Hi {user.first_name},
        
        Your account email has been changed from {old_email} to {new_email}.
        
        Change Details:
        - Date: {timezone.now().strftime('%B %d, %Y at %I:%M %p')}
        - IP: {ip_address or 'Unknown'}
        - Location: {location.get('city', 'Unknown') if location else 'Unknown'}
        
        If you didn't make this change, contact security immediately:
        security@{settings.APP_DOMAIN}
        
        Best regards,
        The {settings.APP_NAME} Security Team
        """
        
        # Send to both old and new email addresses
        emails_sent = 0
        for recipient_email in [old_email, new_email]:
            try:
                msg = EmailMultiAlternatives(
                    subject=subject,
                    body=text_content,
                    to=[recipient_email]
                )
                msg.attach_alternative(html_content, "text/html")
                msg.send()
                emails_sent += 1
                
                # Log successful email
                log_email_sent('email_changed', recipient_email, user_full_name, subject, status='success')
                
            except Exception as email_error:
                logger.error(f"Failed to send email changed notification to {recipient_email}: {str(email_error)}")
                log_email_sent('email_changed', recipient_email, user_full_name, subject, status='failed', error_message=str(email_error))
        
        logger.info(f"Email changed notification sent to {emails_sent}/2 addresses for user {user_full_name}")
        return emails_sent > 0  # Return True if at least one email was sent
        
    except Exception as e:
        error_msg = f"Failed to send email changed notifications for {user_full_name}: {str(e)}"
        logger.error(error_msg)
        
        # Log the failed email
        log_email_sent('email_changed', new_email, user_full_name, subject, status='failed', error_message=str(e))
        
        return False


def _send_custom_email_core(subject, message, recipient_list):
    """Core logic for sending custom email."""
    try:
        email = EmailMessage(subject, message, to=recipient_list)
        email.send()
        logger.info(f"Custom email sent to {recipient_list}")
        return True
    except Exception as e:
        logger.error(f"Failed to send custom email to {recipient_list}: {str(e)}")
        return False

################### CELERY TASK WRAPPERS ##################### 
@shared_task
def send_verification_email(user_email, user_full_name, uid, token, domain):
    """Celery task wrapper for sending verification email."""
    return _send_verification_email_core(user_email, user_full_name, uid, token, domain)

@shared_task
def send_password_reset_email(user_email, user_full_name, uid, token, domain):
    """Celery task wrapper for sending password reset email."""
    return _send_password_reset_email_core(user_email, user_full_name, uid, token, domain)

@shared_task
def send_welcome_email(user_email, user_full_name, domain):
    """Celery task wrapper for sending welcome email."""
    return _send_welcome_email_core(user_email, user_full_name, domain)

@shared_task
def send_password_changed_email(user_email, user_full_name, domain, ip_address=None, user_agent=None, location=None):
    """Celery task wrapper for sending password changed confirmation email."""
    return _send_password_changed_email_core(user_email, user_full_name, domain, ip_address, user_agent, location)

@shared_task
def send_new_login_alert_email(user_email, user_full_name, domain, ip_address=None, user_agent=None, location=None, login_time=None):
    """Celery task wrapper for sending new login alert email."""
    return _send_new_login_alert_email_core(user_email, user_full_name, domain, ip_address, user_agent, location, login_time)

@shared_task
def send_email_changed_email(old_email, new_email, user_full_name, domain, ip_address=None, user_agent=None, location=None):
    """Celery task wrapper for sending email changed confirmation (to both old and new emails)."""
    return _send_email_changed_email_core(old_email, new_email, user_full_name, domain, ip_address, user_agent, location)

@shared_task
def send_custom_email(subject, message, recipient_list):
    """Celery task wrapper for sending custom email."""
    return _send_custom_email_core(subject, message, recipient_list)
################### End EMAILS #####################