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

# Define custom signals
user_signed_in = Signal()

@receiver(user_logged_in, sender=get_user_model())
def log_user_ip(sender, user, request, **kwargs):
    """Handle user login and IP tracking"""
    ip_address = get_client_ip(request)
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    
    try:
        # Check for existing IP record
        ip_record = IPAddress.objects.filter(user=user, ip_address=ip_address).order_by('-created_date').first()
        
        if not ip_record:
            # Asynchronous IP detection
            result = detect_location_by_ip.delay(str(ip_address))
            location = result.get(timeout=2) if result.ready() else {}  # Brief wait, fallback to empty dict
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

            # Create notification for new location sign-in
            if ip_record.city and ip_record.country:  # Only notify if location data exists
                user.create_notification(
                    'security',
                    'New Sign-in Location',
                    f"New sign-in detected from {ip_record.city}, {ip_record.country}. If this wasn't you, secure your account immediately.",
                    link="/security/"
                )

        # Update user's last activity
        user.update_activity()
        
    except Exception as e:
        print(f"Error in log_user_ip: {str(e)}")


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