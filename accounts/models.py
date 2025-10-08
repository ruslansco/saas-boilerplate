from django.db import models
from django.contrib.auth.models import AbstractUser, Group, BaseUserManager
from django.contrib.auth.tokens import default_token_generator
from django.utils import timezone
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils.crypto import get_random_string
from datetime import datetime, timedelta
import uuid
import os
import requests
from urllib.parse import urlparse
from core.models import TimestampAbstract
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
    """
    Generate organized upload path for profile images.
    Format: user_images/{user_uuid}/profile/{timestamp}_{filename}
    
    Industry best practices:
    - Use UUID instead of username (usernames can change, special chars)
    - Include timestamp to prevent overwrites and enable versioning
    - Sanitize filename to prevent security issues
    - Organize by user for easy cleanup and management
    """
    import re
    from pathlib import Path
    
    now = timezone.now()
    
    # Sanitize filename: keep only alphanumeric, dots, hyphens, underscores
    safe_filename = re.sub(r'[^\w\s.-]', '', filename)
    safe_filename = safe_filename.replace(' ', '_')
    
    # Get file extension
    ext = Path(safe_filename).suffix.lower()
    name = Path(safe_filename).stem
    
    # Limit filename length (max 100 chars for name part)
    if len(name) > 100:
        name = name[:100]
    
    # Create timestamped filename to prevent overwrites
    timestamp = now.strftime('%Y%m%d_%H%M%S')
    new_filename = f"{timestamp}_{name}{ext}"
    
    # Use UUID for user folder (more secure and consistent than username)
    return f'user_images/{instance.uuid}/profile/{new_filename}'


def compress_profile_image(image_file):
    """
    Compress and optimize uploaded profile images.
    
    Industry standards:
    - Max file size: 5MB (before compression)
    - Supported formats: JPEG, PNG, WebP
    - Output quality: 85% (optimal balance between quality and size)
    - Max dimensions: 2048x2048 (maintains high quality for displays)
    - Convert PNG to JPEG if no transparency needed
    
    Returns: ContentFile with compressed image or raises ValidationError
    """
    from PIL import Image
    from io import BytesIO
    from django.core.exceptions import ValidationError
    from django.core.files.uploadedfile import InMemoryUploadedFile
    
    # Configuration (industry standards)
    MAX_SIZE_MB = 5
    MAX_DIMENSIONS = (2048, 2048)
    JPEG_QUALITY = 85
    PNG_QUALITY = 85
    WEBP_QUALITY = 85
    ALLOWED_FORMATS = ['JPEG', 'PNG', 'WEBP']
    
    # Validate file size (5MB max)
    max_size_bytes = MAX_SIZE_MB * 1024 * 1024
    if image_file.size > max_size_bytes:
        raise ValidationError(f'Image file size must be less than {MAX_SIZE_MB}MB. Current size: {image_file.size / (1024*1024):.2f}MB')
    
    try:
        # Open image with Pillow
        img = Image.open(image_file)
        
        # Validate format
        if img.format not in ALLOWED_FORMATS:
            raise ValidationError(f'Unsupported image format: {img.format}. Allowed formats: {", ".join(ALLOWED_FORMATS)}')
        
        # Get original format
        original_format = img.format
        output_format = original_format
        
        # Convert RGBA to RGB if needed (for JPEG conversion)
        if img.mode in ('RGBA', 'LA', 'P'):
            # Check if image has transparency
            has_transparency = img.mode == 'RGBA' and any(pixel[3] < 255 for pixel in img.getdata())
            
            if not has_transparency and original_format == 'PNG':
                # Convert PNG to JPEG if no transparency (smaller file size)
                background = Image.new('RGB', img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background
                output_format = 'JPEG'
            elif img.mode != 'RGBA':
                # Convert other formats to RGB/RGBA
                img = img.convert('RGBA' if has_transparency else 'RGB')
        elif img.mode not in ('RGB', 'L'):
            img = img.convert('RGB')
        
        # Resize if image is too large (maintain aspect ratio)
        if img.size[0] > MAX_DIMENSIONS[0] or img.size[1] > MAX_DIMENSIONS[1]:
            img.thumbnail(MAX_DIMENSIONS, Image.Resampling.LANCZOS)
        
        # Compress and save to buffer
        output = BytesIO()
        
        if output_format == 'JPEG':
            # JPEG optimization
            img.save(
                output,
                format='JPEG',
                quality=JPEG_QUALITY,
                optimize=True,
                progressive=True  # Progressive JPEGs load faster
            )
            content_type = 'image/jpeg'
            extension = '.jpg'
        elif output_format == 'PNG':
            # PNG optimization
            img.save(
                output,
                format='PNG',
                optimize=True,
                compress_level=6  # Good balance between compression and speed
            )
            content_type = 'image/png'
            extension = '.png'
        elif output_format == 'WEBP':
            # WebP optimization (modern format, best compression)
            img.save(
                output,
                format='WEBP',
                quality=WEBP_QUALITY,
                method=6  # Better compression
            )
            content_type = 'image/webp'
            extension = '.webp'
        
        output.seek(0)
        
        # Create new filename with correct extension
        original_name = os.path.splitext(image_file.name)[0]
        new_filename = f"{original_name}{extension}"
        
        # Return compressed image as ContentFile
        return ContentFile(output.read(), name=new_filename)
        
    except ValidationError:
        raise
    except Exception as e:
        raise ValidationError(f'Error processing image: {str(e)}')

# --- User & Authentication Models ---
class User(AbstractUser, TimestampAbstract):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, help_text="Unique identifier for the user.")
    full_name = models.CharField(max_length=255, blank=True, help_text="User's full name.")
    phone_number = models.CharField(max_length=17, blank=True, null=True, help_text="User's phone number.")
    
    profile_picture = models.ImageField(upload_to=get_profile_image_upload_path, blank=True, null=True, help_text="User's profile picture.")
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
                picture_name = self.profile_picture.name
                
                # Check if it's a URL (Google profile pictures)
                if picture_name.startswith(('http://', 'https://')):
                    return picture_name
                
                # Check if file exists in storage
                if default_storage.exists(picture_name):
                    return self.profile_picture.url
            except (ValueError, AttributeError):
                pass
        
        # Return None if no valid image found
        return None
    
    def get_profile_picture_display(self):
        """
        Get profile picture info for template display.
        Returns a dict with image info for flexible template usage.
        """
        profile_url = self.get_profile_picture_url()
        has_image = profile_url is not None
        is_google_image = False
        
        if self.profile_picture:
            try:
                picture_name = self.profile_picture.name
                # Check if it's a URL (Google profile pictures)
                is_google_image = picture_name.startswith(('http://', 'https://'))
            except (ValueError, AttributeError):
                pass
        
        return {
            'url': profile_url if profile_url else '/static/assets/images/user-profile.jpeg',
            'has_image': has_image,
            'initials': self.initials,
            'display_name': self.display_name,
            'is_default': not has_image,
            'is_google_image': is_google_image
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
    
    @property
    def profile_completion_percentage(self):
        """Calculate profile completion percentage for SaaS dashboard"""
        total_fields = 10  # Adjust based on essential fields
        completed_fields = 0
        
        # Essential fields for a SaaS profile
        if self.first_name:
            completed_fields += 1
        if self.last_name:
            completed_fields += 1
        if self.email and self.is_email_verified:
            completed_fields += 1
        if self.has_profile_picture():
            completed_fields += 1
        if self.job:
            completed_fields += 1
        if self.work_place:
            completed_fields += 1
        if self.bio:
            completed_fields += 1
        if self.city:
            completed_fields += 1
        if self.website:
            completed_fields += 1
        if self.phone_number:
            completed_fields += 1
        
        return int((completed_fields / total_fields) * 100)

            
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


# --- Email Verification Token ---
class EmailVerificationToken(TimestampAbstract):
    """Token for email verification during signup"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='verification_tokens')
    token = models.CharField(max_length=64, unique=True, default=get_random_string)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Verification token for {self.user.email}"
    
    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(hours=24)
        if not self.token:
            self.token = get_random_string(64)
        super().save(*args, **kwargs)
    
    def is_valid(self):
        """Check if token is still valid"""
        return not self.is_used and timezone.now() < self.expires_at
    
    def mark_as_used(self):
        """Mark token as used"""
        self.is_used = True
        self.save(update_fields=['is_used'])
    
    class Meta:
        db_table = 'accounts_email_verification_token'
        verbose_name = 'Email Verification Token'
        verbose_name_plural = 'Email Verification Tokens'
        ordering = ['-created_date']


# --- Password Reset Token ---
class PasswordResetToken(TimestampAbstract):
    """Token for password reset requests"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_tokens')
    token = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    def __str__(self):
        return f"Password reset for {self.user.email}"
    
    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(hours=1)
        if not self.token:
            self.token = get_random_string(64)
        super().save(*args, **kwargs)
    
    def is_valid(self):
        """Check if token is still valid"""
        return not self.is_used and timezone.now() < self.expires_at
    
    def mark_as_used(self):
        """Mark token as used"""
        self.is_used = True
        self.save(update_fields=['is_used'])
    
    class Meta:
        db_table = 'accounts_password_reset_token'
        verbose_name = 'Password Reset Token'
        verbose_name_plural = 'Password Reset Tokens'
        ordering = ['-created_date']


# --- User Preferences ---
class UserPreferences(TimestampAbstract):
    """User-specific preferences and settings"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='preferences')
    
    # Notification preferences
    email_notifications = models.BooleanField(default=True, help_text="Receive email notifications")
    marketing_emails = models.BooleanField(default=False, help_text="Receive marketing emails")
    product_updates = models.BooleanField(default=True, help_text="Receive product update emails")
    weekly_digest = models.BooleanField(default=False, help_text="Receive weekly digest email")
    
    # Privacy settings
    profile_visibility = models.CharField(
        max_length=20,
        choices=[
            ('public', 'Public'),
            ('private', 'Private'),
            ('team', 'Team Only'),
        ],
        default='public'
    )
    show_email = models.BooleanField(default=False, help_text="Show email on public profile")
    
    # Display preferences
    theme = models.CharField(
        max_length=20,
        choices=[
            ('light', 'Light'),
            ('dark', 'Dark'),
            ('auto', 'Auto'),
        ],
        default='auto'
    )
    items_per_page = models.IntegerField(default=25, help_text="Number of items to show per page")
    
    # Additional settings (JSON field for flexibility)
    custom_settings = models.JSONField(default=dict, blank=True, help_text="Additional custom settings")
    
    def __str__(self):
        return f"Preferences for {self.user.email}"
    
    class Meta:
        db_table = 'accounts_user_preferences'
        verbose_name = 'User Preferences'
        verbose_name_plural = 'User Preferences'


# --- Audit Log ---
class AuditLog(TimestampAbstract):
    """Security and compliance audit log"""
    ACTION_CHOICES = [
        ('user.login', 'User Login'),
        ('user.logout', 'User Logout'),
        ('user.password_change', 'Password Changed'),
        ('user.email_change', 'Email Changed'),
        ('user.profile_update', 'Profile Updated'),
        ('member.added', 'Member Added'),
        ('member.removed', 'Member Removed'),
        ('member.role_changed', 'Member Role Changed'),
        ('invitation.sent', 'Invitation Sent'),
        ('invitation.accepted', 'Invitation Accepted'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    description = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)

    # Additional context (JSON field for flexibility)
    metadata = models.JSONField(default=dict, blank=True, help_text="Additional context about the action")
    
    def __str__(self):
        return f"{self.action} by {self.user} at {self.created_date}"
    
    @classmethod
    def log(cls, action, user=None, description='', ip_address=None, user_agent=None, team=None, **metadata):
        """Convenience method to create audit log entries"""
        return cls.objects.create(
            user=user,
            action=action,
            description=description,
            ip_address=ip_address,
            user_agent=user_agent,
            team=team,
            metadata=metadata
        )
    
    class Meta:
        db_table = 'accounts_audit_log'
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
        ordering = ['-created_date']
        indexes = [
            models.Index(fields=['-created_date']),
            models.Index(fields=['user', '-created_date']),
            models.Index(fields=['action', '-created_date']),
        ]