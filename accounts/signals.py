"""
Django signals for App Name application
Handles automatic actions on model changes and user events
"""
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save, pre_save
from django.dispatch import Signal
from django.db.models.signals import post_migrate
from django.core.files.base import ContentFile
from django.contrib.auth.models import Group
from django.utils import timezone
from django.conf import settings
import logging

from .models import User, IPAddress
from .tasks import detect_location_by_ip

logger = logging.getLogger(__name__)

# Import email service functions
try:
    from communications.service import (
        send_welcome_email,
        send_project_created_email,
        send_project_submitted_email,
        send_security_alert,
        email_service
    )
    EMAIL_SERVICE_AVAILABLE = True
except ImportError:
    EMAIL_SERVICE_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("Email service not available - emails will not be sent")

logger = logging.getLogger(__name__)

# Define custom signals
user_signed_in = Signal()

@receiver(post_save, sender=User)
def user_post_save_handler(sender, instance, created, **kwargs):
    """Handle user creation and updates"""
    if created:
        # Send welcome email to new users
        if EMAIL_SERVICE_AVAILABLE:
            try:
                send_welcome_email(instance)
                logger.info(f"Welcome email sent to new user: {instance.email}")
            except Exception as e:
                logger.error(f"Failed to send welcome email to {instance.email}: {str(e)}")
                # Create a notification as fallback if email fails
                try:
                    instance.create_notification(
                        'system',
                        'Welcome to App Name',
                        'Welcome to App Name! Your account has been successfully created. Start exploring our platform.',
                        link="/dashboard/"
                    )
                except Exception as notification_error:
                    logger.error(f"Failed to create welcome notification: {str(notification_error)}")


@receiver(user_logged_in, sender=get_user_model())
def log_user_ip(sender, user, request, **kwargs):
    """Handle user login and IP tracking"""
    ip_address = get_client_ip(request)
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    
    try:
        # Check for existing IP record
        ip_record = IPAddress.objects.filter(user=user, ip_address=ip_address).order_by('-created_date').first()
        
        if not ip_record:
            location = {}
            
            # Try to use Celery for asynchronous IP detection
            try:
                result = detect_location_by_ip.delay(str(ip_address))
                location = result.get(timeout=2) if result.ready() else {}
            except Exception as celery_error:
                # Fallback: Try synchronous location detection if Celery fails
                logger.warning(f"Celery unavailable for IP detection: {str(celery_error)}")
                try:
                    # Import the synchronous function from tasks
                    from .tasks import _detect_location_by_ip_core
                    # Call the core function directly (synchronously)
                    location = _detect_location_by_ip_core(str(ip_address)) or {}
                except Exception as sync_error:
                    logger.warning(f"Synchronous IP detection also failed: {str(sync_error)}")
                    location = {}
            
            # Create IP record with location data (if available)
            ip_record = IPAddress.objects.create(
                user=user,
                ip_address=ip_address,
                continent=location.get('continent'),
                country=location.get('country'),
                country_short=location.get('country_short'),
                state=location.get('state'),
                state_short=location.get('state_short'),
                city=location.get('city'),
                zipcode=location.get('zipcode'),
                network=location.get('network'),
                latitude=float(location.get('latitude', 0.0)) if location.get('latitude') else None,
                longitude=float(location.get('longitude', 0.0)) if location.get('longitude') else None,
            )

        # Update user's last activity
        user.update_activity()
        
    except Exception as e:
        logger.error(f"Error in log_user_ip: {str(e)}")


@receiver(user_login_failed)
def user_login_failed_handler(sender, credentials, request, **kwargs):
    """Handle failed login attempts"""
    try:
        email = credentials.get('username')  # Assuming username is email
        if not email:
            return
            
        ip_address = get_client_ip(request)
        
        # Try to find the user
        try:
            user = User.objects.get(email=email)
                
        except User.DoesNotExist:
            # Log the attempt but don't send email for non-existent users
            print(f"Failed login attempt for non-existent email: {email}")

    except Exception as e:
        print(f"Error in user_login_failed_handler: {str(e)}")


def get_client_ip(request):
    """Extract client IP from request"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def parse_user_agent(user_agent_string):
    """Parse user agent string to extract device info"""
    try:
        if 'Mobile' in user_agent_string:
            device_type = 'Mobile'
        elif 'Tablet' in user_agent_string:
            device_type = 'Tablet'
        else:
            device_type = 'Desktop'
            
        # Extract browser info
        if 'Chrome' in user_agent_string:
            browser = 'Chrome'
        elif 'Firefox' in user_agent_string:
            browser = 'Firefox'
        elif 'Safari' in user_agent_string and 'Chrome' not in user_agent_string:
            browser = 'Safari'
        elif 'Edge' in user_agent_string:
            browser = 'Edge'
        else:
            browser = 'Unknown'
            
        return f"{browser} on {device_type}"
        
    except:
        return "Unknown device"


def get_recent_failed_attempts(email, ip_address, hours=24):
    """Count recent failed login attempts"""
    try:
        from datetime import timedelta
        from .models import UserActivityLog
        
        since = timezone.now() - timedelta(hours=hours)
        
        # Count failed attempts from this IP
        count = UserActivityLog.objects.filter(
            created_date__gte=since,
            event_type='login_failed',
            ip_address=ip_address
        ).count()
        
        return count
        
    except:
        return 1  # Default to 1 if we can't count