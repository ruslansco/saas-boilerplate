from django.db import models
from django.contrib.auth.models import AbstractUser, Group, BaseUserManager
from django.utils import timezone
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from datetime import datetime, timedelta
import uuid
import os
import requests
from urllib.parse import urlparse

from .choices import (
    COUNTRY_CHOICES, STATE_CHOICES, OCCUPATION_CHOICES, JOB_CHOICES,
    PREFERRED_CONTACT_CHOICES
)

# --- User Authentication Manager ---
class UserManager(BaseUserManager):
    def get_by_natural_key(self, username):
        """Required method for Django authentication"""
        return self.get(**{self.model.USERNAME_FIELD: username})
    
    def create_user(self, email, password=None, **extra_fields):
        """Create and return a regular user with an email and password."""
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        
        # Set username to email if not provided in extra_fields
        if 'username' not in extra_fields:
            extra_fields['username'] = email
        
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

# --- Upload Path Functions ---
def get_profile_image_upload_path(instance, filename):
    now = timezone.now()
    return f'user_images/{instance.username}/{now.year}/{now.month:02d}/{filename}'


# --- Abstract Base Model ---
class TimestampAbstract(models.Model):
    created_date = models.DateTimeField(auto_now_add=True, help_text="Date and time when the record was created.")
    updated_date = models.DateTimeField(auto_now=True, help_text="Date and time when the record was last updated.")

    class Meta:
        abstract = True
        

# --- User & Authentication Models ---
class User(AbstractUser, TimestampAbstract):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, help_text="Unique identifier for the user.")
    full_name = models.CharField(max_length=255, blank=True, help_text="User's full name.")
    phone_number = models.CharField(max_length=17, blank=True, null=True, help_text="User's phone number.")
    
    profile_picture = models.ImageField(upload_to=get_profile_image_upload_path, blank=True, default='default_images/face_images/default-user-image.png', help_text="User's profile picture.")
    date_of_birth = models.DateField(blank=True, null=True, help_text="User's date of birth.")
    
    city = models.CharField(max_length=255, blank=True, null=True, help_text="User's city of residence.")
    state = models.CharField(max_length=2, choices=STATE_CHOICES, blank=True, null=True, help_text="User's state of residence.")
    country = models.CharField(max_length=2, choices=COUNTRY_CHOICES, blank=True, null=True, help_text="User's country of residence.")
    zipcode = models.CharField(max_length=10, blank=True, null=True, help_text="User's ZIP code.")
    
    website = models.URLField(blank=True, null=True, help_text="User's personal website URL.")
    # Added choices for preferred_contact_method
    preferred_contact_method = models.CharField(
        max_length=20,
        choices=PREFERRED_CONTACT_CHOICES, # Define these choices in choices.py
        blank=True,
        help_text="User's preferred method of contact (e.g., Email, Phone, Chat)."
    )
    
    is_email_verified = models.BooleanField(default=False, help_text="Indicates if the user's email has been verified.")
    is_phone_verified = models.BooleanField(default=False, help_text="Indicates if the user's phone number has been verified.")
    
    job = models.CharField(max_length=255, choices=JOB_CHOICES, blank=True, null=True, help_text="User's job title.")
    job_occupation = models.CharField(max_length=255, choices=OCCUPATION_CHOICES, blank=True, null=True, help_text="User's occupation.")
    other_job = models.CharField(max_length=255, blank=True, null=True, help_text="User's job title if not in predefined choices.")
    other_job_occupation = models.CharField(max_length=255, blank=True, null=True, help_text="User's occupation if not in predefined choices.")
    work_place = models.CharField(max_length=255, blank=True, null=True, help_text="User's place of work.")
    
    linkedin_url = models.URLField(blank=True, null=True, help_text="User's LinkedIn profile URL.")
    twitter_url = models.URLField(blank=True, null=True, help_text="User's Twitter profile URL.")
    facebook_url = models.URLField(blank=True, null=True, help_text="User's Facebook profile URL.")
    github_url = models.URLField(blank=True, null=True, help_text="User's GitHub profile URL.")
    telegram_url = models.CharField(max_length=255, blank=True, null=True, help_text="User's Telegram profile URL.")
    bio = models.TextField(blank=True, null=True, help_text="User's biography.")
    
    last_activity = models.DateTimeField(default=timezone.now, help_text="Date and time of the user's last activity.")
    last_seen = models.DateTimeField(blank=True, null=True, help_text="Date and time when the user was last seen online.")

    # New fields
    #timezone = models.CharField(max_length=50, blank=True, null=True, choices=[(tz, tz) for tz in pytz.common_timezones], help_text="User's preferred timezone.")
    language_preference = models.CharField(max_length=10, default='en-us', help_text="User's preferred language (e.g., 'en-us', 'es').")
    marketing_consent = models.BooleanField(default=False, help_text="User consents to receive marketing communications.")
    referral_code_used = models.CharField(max_length=50, blank=True, null=True, help_text="Referral code used during sign-up, if any.")
    
    # Stripe integration
    stripe_customer_id = models.CharField(max_length=255, blank=True, null=True, help_text="Stripe Customer ID for payment processing.")

    # Custom manager
    objects = UserManager()

    def __str__(self):
        return self.username
    
    class Meta:
        db_table = 'accounts_user'
        managed = True
        verbose_name = 'User'
        verbose_name_plural = 'Users'
    
    def get_group_name(self):
        groups = self.groups.all()
        return groups.first().name if groups.exists() else 'No group'

    def has_group(self, group_name):
        return self.groups.filter(name=group_name).exists()

    def update_activity(self):
        self.last_activity = timezone.now()
        self.save(update_fields=['last_activity'])

    def address(self):
        parts = [self.city, self.state, self.zipcode, self.country]
        return ", ".join(part for part in parts if part)

    def get_recent_activity(self, days=7):
        """Get recent user activity within specified days"""
        from datetime import timedelta
        since = timezone.now() - timedelta(days=days)
        return self.activities.filter(created_date__gte=since).order_by('-created_date')
    
    def is_online(self, minutes=15):
        """Check if user has been active recently"""
        if not self.last_activity:
            return False
        from datetime import timedelta
        threshold = timezone.now() - timedelta(minutes=minutes)
        return self.last_activity > threshold
    
    @property
    def display_name(self):
        """Get user's display name with fallbacks"""
        return self.full_name or self.get_full_name() or self.username
    
    @property
    def initials(self):
        """Get user's initials for avatar display"""
        if self.full_name:
            parts = self.full_name.split()
            return ''.join([part[0].upper() for part in parts[:2]])
        return self.username[0].upper() if self.username else 'U'
    
    def get_profile_picture_url(self):
        """
        Get the profile picture URL with proper fallbacks.
        This method is template-friendly and handles missing files gracefully.
        """
        if self.profile_picture:
            try:
                # Check if it's a URL (Google profile pictures)
                if self.profile_picture.name.startswith(('http://', 'https://')):
                    return self.profile_picture.name
                
                # Check if file exists in storage
                if default_storage.exists(self.profile_picture.name):
                    return self.profile_picture.url
            except (ValueError, AttributeError):
                pass
        
        # Return default image path
        return '/static/assets/images/user-profile.jpeg'
    
    def get_profile_picture_display(self):
        """
        Get profile picture info for template display.
        Returns a dict with image info for flexible template usage.
        """
        profile_url = self.get_profile_picture_url()
        is_default = profile_url.endswith('user-profile.jpeg')
        
        return {
            'url': profile_url,
            'has_image': not is_default,
            'initials': self.initials,
            'display_name': self.display_name,
            'is_default': is_default,
            'is_google_image': self.profile_picture and self.profile_picture.name.startswith(('http://', 'https://'))
        }
    
    def import_google_profile_image(self, google_picture_url):
        """
        Import and save profile image from Google OAuth.
        Returns True if successful, False otherwise.
        """
        if not google_picture_url or not google_picture_url.startswith(('http://', 'https://')):
            return False
        
        try:
            # For now, just store the URL directly
            # In production, you might want to download and store locally
            self.profile_picture = google_picture_url
            return True
            
        except Exception as e:
            print(f"Error importing Google profile image: {e}")
            return False
    
    def download_and_save_google_image(self, google_picture_url):
        """
        Download Google profile image and save it locally.
        Use this method if you want to store images locally instead of URLs.
        """
        if not google_picture_url or not google_picture_url.startswith(('http://', 'https://')):
            return False
        
        try:
            # Download the image from Google
            response = requests.get(google_picture_url, timeout=10, stream=True)
            response.raise_for_status()
            
            # Validate it's an image
            content_type = response.headers.get('content-type', '')
            if not content_type.startswith('image/'):
                return False
            
            # Get file extension from content type
            if 'jpeg' in content_type or 'jpg' in content_type:
                extension = 'jpg'
            elif 'png' in content_type:
                extension = 'png'
            else:
                extension = 'jpg'  # Default fallback
            
            # Create filename
            filename = f'google_profile_{self.uuid}.{extension}'
            
            # Save the image
            self.profile_picture.save(
                filename,
                ContentFile(response.content),
                save=False  # Don't save the model yet
            )
            
            return True
            
        except Exception as e:
            print(f"Error downloading Google profile image: {e}")
            return False
    
    def has_profile_picture(self):
        """Check if user has a profile picture (not default)"""
        return bool(self.profile_picture and 
                   not self.get_profile_picture_url().endswith('user-profile.jpeg'))

            
class IPAddress(TimestampAbstract):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ip_addresses', help_text="User associated with this IP address.")
    ip_address = models.GenericIPAddressField(help_text="IP address of the user.")
    continent = models.CharField(max_length=1000, blank=True, null=True, help_text="Continent of the IP address.")
    country = models.CharField(max_length=1000, blank=True, null=True, help_text="Country of the IP address.")
    country_short = models.CharField(max_length=50, blank=True, null=True, help_text="Short country code of the IP address.")
    state = models.CharField(max_length=1000, blank=True, null=True, help_text="State of the IP address.")
    state_short = models.CharField(max_length=50, blank=True, null=True, help_text="Short state code of the IP address.")
    city = models.CharField(max_length=1000, blank=True, null=True, help_text="City of the IP address.")
    zipcode = models.CharField(max_length=1000, blank=True, null=True, help_text="ZIP code of the IP address.")
    network = models.CharField(max_length=1000, blank=True, null=True, help_text="Network of the IP address.")
    latitude = models.FloatField(blank=True, null=True, help_text="Latitude of the IP address.")
    longitude = models.FloatField(blank=True, null=True, help_text="Longitude of the IP address.")

    def __str__(self):
        return self.ip_address
    
    @property
    def location_display(self):
        """Get formatted location string"""
        parts = []
        if self.city:
            parts.append(self.city)
        if self.state_short:
            parts.append(self.state_short)
        if self.country_short:
            parts.append(self.country_short)
        return ', '.join(parts) or 'Unknown Location'
    
    @property
    def is_suspicious(self):
        """Check if this IP might be suspicious based on activity patterns"""
        # Simple heuristic - you can expand this
        recent_logins = self.user.ip_addresses.filter(
            created_date__gte=timezone.now() - timedelta(hours=24)
        ).count()
        return recent_logins > 5  # More than 5 different IPs in 24 hours
    
    def get_distance_from(self, other_ip):
        """Calculate distance between two IP locations in km"""
        if not all([self.latitude, self.longitude, other_ip.latitude, other_ip.longitude]):
            return None
        
        from math import radians, sin, cos, sqrt, atan2
        
        # Haversine formula
        R = 6371  # Earth's radius in km
        
        lat1, lon1 = radians(self.latitude), radians(self.longitude)
        lat2, lon2 = radians(other_ip.latitude), radians(other_ip.longitude)
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        
        return R * c

    class Meta:
        db_table = 'accounts_iprecord'
        managed = True
        verbose_name = 'IP Address'
        verbose_name_plural = 'IP Addresses'

class UserActivity(TimestampAbstract):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='activities', help_text="User associated with this activity.")
    performed_action = models.CharField(max_length=255, help_text="Action performed by the user.")
    performed_action_details = models.TextField(null=True, blank=True, help_text="Additional details about the action performed.")
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='activities_performed', help_text="User who performed the action (if different from the associated user).")
    
    def __str__(self):
        return f"{self.user} - {self.performed_action} - {self.created_date}"
    
    class Meta:
        db_table = 'accounts_user_activity'
        managed = True
        verbose_name = 'User Activity'
        verbose_name_plural = 'User Activities'


class UserActivityLog(TimestampAbstract):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='activity_logs', help_text="User associated with this activity log.")
    session_id = models.CharField(max_length=100, null=True, blank=True, help_text="Session ID for the user activity.")
    path = models.CharField(max_length=255, help_text="Path of the page accessed.")
    method = models.CharField(max_length=10, help_text="HTTP method used for the request.")
    next_page_time = models.DateTimeField(null=True, blank=True, help_text="Time when the user navigated to the next page.")
    time_spent = models.DurationField(null=True, blank=True, help_text="Time spent on the page.")
    ip_address = models.GenericIPAddressField(null=True, blank=True, help_text="IP address of the user for this activity.")
    ip_info = models.ForeignKey(IPAddress, on_delete=models.SET_NULL, null=True, blank=True, related_name='user_activity_logs', help_text="Detailed IP information for this activity.")
    user_agent = models.TextField(null=True, blank=True, help_text="User agent string of the browser used.")
    referrer = models.URLField(max_length=500, null=True, blank=True, help_text="Referrer URL for this activity.")
    status_code = models.IntegerField(null=True, blank=True, help_text="HTTP status code of the response.")
    query_params = models.TextField(null=True, blank=True, help_text="Query parameters of the request.")
    event_type = models.CharField(max_length=50, default='page_view', help_text="Type of event logged (e.g., page_view, button_click).")

    def __str__(self):
        return f"{self.user} - {self.path} - {self.created_date}"
    
    class Meta:
        db_table = 'accounts_user_activity_log'
        managed = True
        verbose_name = 'User Activity Log'
        verbose_name_plural = 'User Activity Logs'