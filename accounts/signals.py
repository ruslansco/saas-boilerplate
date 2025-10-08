"""
Django signals for App Name application
Handles automatic actions on model changes and user events
"""
from django.contrib.auth.signals import user_logged_in, user_login_failed, user_logged_out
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

from .models import User, IPAddress, UserPreferences, AuditLog
from .utils import get_client_ip, generate_username, generate_user_token, generate_user_uid
from .tasks import detect_location_by_ip

logger = logging.getLogger(__name__)

# No automatic email sending in signals - handled explicitly in views

logger = logging.getLogger(__name__)

# Define custom signals
user_signed_in = Signal()
# User creation handled explicitly in views - no automatic email sending needed


@receiver(post_save, sender=User)
def create_user_preferences(sender, instance, created, **kwargs):
    """
    Automatically create UserPreferences when a new user is created
    """
    if created:
        try:
            UserPreferences.objects.create(user=instance)
            logger.info(f"Created preferences for user: {instance.email}")
        except Exception as e:
            logger.error(f"Failed to create preferences for user {instance.email}: {str(e)}")

@receiver(user_logged_in, sender=get_user_model())
def log_user_ip(sender, user, request, **kwargs):
    """Handle user login and IP tracking"""
    ip_address = get_client_ip(request)
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    
    try:
        # Check for existing IP record
        ip_record = IPAddress.objects.filter(user=user, ip_address=ip_address).order_by('-created_date').first()
        is_new_location = not ip_record  # Track if this is a new location
        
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
        
        # Create audit log for successful login
        try:
            AuditLog.log(
                action='user.login',
                user=user,
                description=f"User logged in from {ip_record.location_display if ip_record else 'Unknown location'}",
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={
                    'is_new_location': is_new_location,
                    'location': location if is_new_location else {}
                }
            )
        except Exception as audit_error:
            logger.error(f"Failed to create audit log for login: {str(audit_error)}")
        
        # Send new login alert if this is a new location/device
        if is_new_location and hasattr(request, 'META'):
            try:
                from communications.tasks import send_new_login_alert_email, _send_new_login_alert_email_core
                from django.contrib.sites.shortcuts import get_current_site
                
                # Get location data for the email
                current_site = get_current_site(request)
                location_data = {
                    'city': ip_record.city if ip_record else location.get('city', 'Unknown'),
                    'region': ip_record.state if ip_record else location.get('state', ''),
                    'country': ip_record.country if ip_record else location.get('country', 'Unknown'),
                }
                
                # Send new login alert email
                try:
                    # Try Celery first
                    send_new_login_alert_email.delay(
                        user.email, 
                        user.full_name, 
                        current_site.domain,
                        ip_address,
                        user_agent,
                        location_data,
                        timezone.now()
                    )
                    logger.info(f"New login alert email queued for {user.email} from {ip_address}")
                except Exception as celery_error:
                    # Fallback to synchronous sending
                    logger.warning(f"Celery unavailable for new login alert: {str(celery_error)}")
                    _send_new_login_alert_email_core(
                        user.email, 
                        user.full_name, 
                        current_site.domain,
                        ip_address,
                        user_agent,
                        location_data,
                        timezone.now()
                    )
                    logger.info(f"New login alert email sent synchronously for {user.email}")
                    
            except Exception as email_error:
                logger.error(f"Failed to send new login alert for {user.email}: {str(email_error)}")
        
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
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # Try to find the user
        try:
            user = User.objects.get(email=email)
            
            # Create audit log for failed login attempt
            try:
                AuditLog.log(
                    action='user.login_failed',
                    user=user,
                    description=f"Failed login attempt",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    metadata={
                        'email': email,
                        'reason': 'invalid_credentials'
                    }
                )
            except Exception as audit_error:
                logger.error(f"Failed to create audit log for failed login: {str(audit_error)}")
                
        except User.DoesNotExist:
            # Log the attempt but don't send email for non-existent users
            logger.warning(f"Failed login attempt for non-existent email: {email}")
            
            # Still log to audit for security monitoring
            try:
                AuditLog.log(
                    action='user.login_failed',
                    user=None,
                    description=f"Failed login attempt for non-existent user",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    metadata={
                        'email': email,
                        'reason': 'user_not_found'
                    }
                )
            except Exception as audit_error:
                logger.error(f"Failed to create audit log: {str(audit_error)}")

    except Exception as e:
        logger.error(f"Error in user_login_failed_handler: {str(e)}")


@receiver(user_logged_out)
def log_user_logout(sender, user, request, **kwargs):
    """Handle user logout and create audit log"""
    if not user:
        return
        
    try:
        ip_address = get_client_ip(request) if request else None
        user_agent = request.META.get('HTTP_USER_AGENT', '') if request else ''
        
        # Create audit log for logout
        AuditLog.log(
            action='user.logout',
            user=user,
            description=f"User logged out",
            ip_address=ip_address,
            user_agent=user_agent
        )
        logger.info(f"User {user.email} logged out")
        
    except Exception as e:
        logger.error(f"Error in log_user_logout: {str(e)}")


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