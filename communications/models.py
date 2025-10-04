from django.db import models
from django.utils import timezone
from django.utils.text import slugify
import uuid

from core.models import TimestampAbstract
from accounts.models import User
from .choices import EMAIL_TYPE_CHOICES, EMAIL_STATUS_CHOICES, EMAIL_PRIORITY_CHOICES, SUPPORT_TICKET_CATEGORY_CHOICES, SUPPORT_TICKET_PRIORITY_CHOICES, SUPPORT_TICKET_STATUS_CHOICES, SUPPORT_TICKET_CATEGORY_CHOICES

# Custom Managers for common queries
class EmailManager(models.Manager):
    def pending_send(self):
        """Get emails pending to be sent"""
        return self.filter(status='scheduled', scheduled_at__lte=timezone.now())
    
    def failed_retryable(self, max_retries=3):
        """Get failed emails that can be retried"""
        return self.filter(status='failed', retry_count__lt=max_retries)
    
    def by_campaign_type(self, email_type):
        """Get emails by campaign type"""
        return self.filter(email_type=email_type)
    
    def engagement_stats(self, days=30):
        """Get engagement statistics"""
        from datetime import timedelta
        since = timezone.now() - timedelta(days=days)
        
        queryset = self.filter(sent_at__gte=since)
        total = queryset.count()
        
        if total == 0:
            return {'total': 0, 'delivered': 0, 'opened': 0, 'clicked': 0}
        
        return {
            'total': total,
            'delivered': queryset.filter(status__in=['delivered', 'opened', 'clicked']).count(),
            'opened': queryset.exclude(opened_at__isnull=True).count(),
            'clicked': queryset.exclude(clicked_at__isnull=True).count()
        }

# Create your models here.
# --- Email System Models ---
class EmailTemplate(TimestampAbstract):
    """Store reusable email templates"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, help_text="Unique identifier for the email template.")
    name = models.CharField(max_length=255, unique=True, help_text="Name of the email template.")
    slug = models.SlugField(max_length=255, unique=True, blank=True, help_text="URL-friendly identifier for the template.")
    email_type = models.CharField(max_length=50, choices=EMAIL_TYPE_CHOICES, help_text="Type of email this template is for.")
    
    subject_template = models.CharField(max_length=255, help_text="Email subject template with variables like {{ user.first_name }}.")
    html_template = models.TextField(help_text="HTML template content with Django template syntax.")
    text_template = models.TextField(blank=True, null=True, help_text="Plain text version of the email template.")
    
    # Template variables documentation
    available_variables = models.JSONField(default=dict, blank=True, help_text="Documentation of available template variables, e.g., {'user': 'User object', 'project': 'Project object'}.")
    
    is_active = models.BooleanField(default=True, help_text="Whether this template is active and available for use.")
    is_default = models.BooleanField(default=False, help_text="Whether this is the default template for its email type.")
    
    # Email settings
    from_name = models.CharField(max_length=255, default="GenDMV Team", help_text="Display name for the sender.")
    from_email = models.EmailField(default="hello@gendmv.com", help_text="Email address for the sender.")
    reply_to = models.EmailField(blank=True, null=True, help_text="Reply-to email address.")
    
    # Analytics and testing
    usage_count = models.PositiveIntegerField(default=0, help_text="Number of times this template has been used.")
    last_used = models.DateTimeField(blank=True, null=True, help_text="When this template was last used.")
    
    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            self.slug = base_slug
            counter = 1
            while EmailTemplate.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{base_slug}-{counter}"
                counter += 1
        
        # Ensure only one default template per email type
        if self.is_default:
            EmailTemplate.objects.filter(email_type=self.email_type, is_default=True).exclude(pk=self.pk).update(is_default=False)
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.name} ({self.get_email_type_display()})"
    
    def increment_usage(self):
        """Increment usage count and update last used timestamp"""
        self.usage_count += 1
        self.last_used = timezone.now()
        self.save(update_fields=['usage_count', 'last_used'])
    
    class Meta:
        db_table = 'communications_emailtemplate'
        managed = True
        verbose_name = 'Email Template'
        verbose_name_plural = 'Email Templates'
        indexes = [
            models.Index(fields=['email_type', 'is_active']),
            models.Index(fields=['slug']),
        ]


class Email(TimestampAbstract):
    """Store individual email records"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, help_text="Unique identifier for the email.")
    
    # Email metadata
    email_type = models.CharField(max_length=50, choices=EMAIL_TYPE_CHOICES, help_text="Type of email being sent.")
    template = models.ForeignKey(EmailTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='emails', help_text="Template used for this email.")
    
    # Recipient information
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_emails', help_text="User who received this email.")
    to_email = models.EmailField(help_text="Email address where the email was sent.")
    to_name = models.CharField(max_length=255, blank=True, null=True, help_text="Display name of the recipient.")
    
    # Sender information
    from_email = models.EmailField(help_text="Email address from which the email was sent.")
    from_name = models.CharField(max_length=255, default="GenDMV Team", help_text="Display name of the sender.")
    reply_to = models.EmailField(blank=True, null=True, help_text="Reply-to email address.")
    
    # Email content
    subject = models.CharField(max_length=255, help_text="Email subject line.")
    html_content = models.TextField(help_text="Rendered HTML content of the email.")
    text_content = models.TextField(blank=True, null=True, help_text="Plain text version of the email content.")
    
    # Email status and delivery
    status = models.CharField(max_length=20, choices=EMAIL_STATUS_CHOICES, default='draft', help_text="Current status of the email.")
    priority = models.CharField(max_length=10, choices=EMAIL_PRIORITY_CHOICES, default='normal', help_text="Priority level of the email.")
    
    # Scheduling
    scheduled_at = models.DateTimeField(blank=True, null=True, help_text="When the email is scheduled to be sent.")
    sent_at = models.DateTimeField(blank=True, null=True, help_text="When the email was actually sent.")
    delivered_at = models.DateTimeField(blank=True, null=True, help_text="When the email was delivered.")
    
    # Analytics
    opened_at = models.DateTimeField(blank=True, null=True, help_text="When the email was first opened.")
    clicked_at = models.DateTimeField(blank=True, null=True, help_text="When links in the email were first clicked.")
    unsubscribed_at = models.DateTimeField(blank=True, null=True, help_text="When the user unsubscribed via this email.")
    
    # Error handling
    error_message = models.TextField(blank=True, null=True, help_text="Error message if email sending failed.")
    retry_count = models.PositiveIntegerField(default=0, help_text="Number of times sending this email has been retried.")
    
    # Context data used for rendering
    context_data = models.JSONField(default=dict, blank=True, help_text="Context data used to render the email template.")
    
    # External service integration
    external_id = models.CharField(max_length=255, blank=True, null=True, help_text="ID from external email service (e.g., SendGrid message ID).")
    
    # Related objects
    #related_project = models.ForeignKey('Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='emails', help_text="Project related to this email, if any.")
    # Delayed import to avoid circular import issues
    #related_notification = models.ForeignKey('communications.Notification', on_delete=models.SET_NULL, null=True, blank=True, related_name='emails', help_text="Notification that triggered this email, if any.")
    
    # Custom manager
    objects = EmailManager()
    
    def __str__(self):
        return f"{self.get_email_type_display()} to {self.to_email} - {self.status}"
    
    def mark_as_sent(self):
        """Mark email as sent and set sent timestamp"""
        self.status = 'sent'
        self.sent_at = timezone.now()
        self.save(update_fields=['status', 'sent_at'])
    
    def mark_as_delivered(self):
        """Mark email as delivered and set delivered timestamp"""
        self.status = 'delivered'
        self.delivered_at = timezone.now()
        self.save(update_fields=['status', 'delivered_at'])
    
    def mark_as_opened(self):
        """Mark email as opened and set opened timestamp"""
        if not self.opened_at:
            self.opened_at = timezone.now()
            self.status = 'opened'
            self.save(update_fields=['status', 'opened_at'])
    
    def mark_as_clicked(self):
        """Mark email as clicked and set clicked timestamp"""
        if not self.clicked_at:
            self.clicked_at = timezone.now()
            self.status = 'clicked'
            self.save(update_fields=['status', 'clicked_at'])
    
    @property
    def delivery_time(self):
        """Get time taken to deliver email"""
        if self.sent_at and self.delivered_at:
            return self.delivered_at - self.sent_at
        return None
    
    @property
    def engagement_score(self):
        """Calculate email engagement score (0-100)"""
        score = 0
        if self.status == 'delivered':
            score += 25
        if self.opened_at:
            score += 35
        if self.clicked_at:
            score += 40
        return score
    
    @property
    def is_marketing_email(self):
        """Check if this is a marketing email"""
        marketing_types = ['newsletter', 'subscription_notification', 'custom']
        return self.email_type in marketing_types
    
    def get_open_time_delta(self):
        """Get time between delivery and first open"""
        if self.delivered_at and self.opened_at:
            return self.opened_at - self.delivered_at
        return None
    
    @classmethod
    def get_campaign_stats(cls, email_type=None, days=30):
        """Get email campaign statistics"""
        from datetime import timedelta
        
        queryset = cls.objects.filter(
            sent_at__gte=timezone.now() - timedelta(days=days)
        )
        
        if email_type:
            queryset = queryset.filter(email_type=email_type)
        
        total = queryset.count()
        if total == 0:
            return {
                'sent': 0, 'delivered': 0, 'opened': 0, 'clicked': 0,
                'delivery_rate': 0, 'open_rate': 0, 'click_rate': 0
            }
        
        delivered = queryset.filter(status__in=['delivered', 'opened', 'clicked']).count()
        opened = queryset.exclude(opened_at__isnull=True).count()
        clicked = queryset.exclude(clicked_at__isnull=True).count()
        
        return {
            'sent': total,
            'delivered': delivered,
            'opened': opened,
            'clicked': clicked,
            'delivery_rate': round((delivered / total) * 100, 2),
            'open_rate': round((opened / delivered) * 100, 2) if delivered > 0 else 0,
            'click_rate': round((clicked / opened) * 100, 2) if opened > 0 else 0
        }
    
    def mark_as_failed(self, error_message):
        """Mark email as failed and store error message"""
        self.status = 'failed'
        self.error_message = error_message
        self.retry_count += 1
        self.save(update_fields=['status', 'error_message', 'retry_count'])
    
    def can_retry(self, max_retries=3):
        """Check if email can be retried"""
        return self.status in ['failed', 'bounced'] and self.retry_count < max_retries
    
    def get_tracking_pixel_url(self):
        """Generate tracking pixel URL for open tracking"""
        from django.urls import reverse
        # For now, return a placeholder until we implement email tracking
        return f"/email/track/pixel/{self.uuid}/"
    
    def get_unsubscribe_url(self):
        """Generate unsubscribe URL"""
        from django.urls import reverse
        return reverse('gendmv:unsubscribe_via_link', kwargs={'email_uuid': self.uuid})
    
    class Meta:
        db_table = 'communications_email'
        managed = True
        verbose_name = 'Email'
        verbose_name_plural = 'Emails'
        indexes = [
            models.Index(fields=['recipient', 'status']),
            models.Index(fields=['email_type', 'status']),
            models.Index(fields=['sent_at']),
            models.Index(fields=['status', 'scheduled_at']),
            #models.Index(fields=['related_project']),
        ]


class EmailAttachment(TimestampAbstract):
    """Store email attachments"""
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name='attachments', help_text="Email this attachment belongs to.")
    filename = models.CharField(max_length=255, help_text="Original filename of the attachment.")
    file_path = models.FileField(upload_to='email_attachments/', help_text="Path to the attachment file.")
    content_type = models.CharField(max_length=100, help_text="MIME content type of the attachment.")
    file_size = models.PositiveIntegerField(help_text="Size of the attachment in bytes.")
    
    def __str__(self):
        return f"{self.filename} ({self.email})"
    
    def save(self, *args, **kwargs):
        if self.file_path:
            self.file_size = self.file_path.size
        super().save(*args, **kwargs)
    
    class Meta:
        db_table = 'communications_emailattachment'
        managed = True
        verbose_name = 'Email Attachment'
        verbose_name_plural = 'Email Attachments'


class EmailQueue(TimestampAbstract):
    """Queue for managing email sending"""
    email = models.OneToOneField(Email, on_delete=models.CASCADE, related_name='queue_item', help_text="Email to be sent.")
    priority = models.CharField(max_length=10, choices=EMAIL_PRIORITY_CHOICES, default='normal', help_text="Priority of this email in the queue.")
    scheduled_at = models.DateTimeField(default=timezone.now, help_text="When this email should be sent.")
    max_retries = models.PositiveIntegerField(default=3, help_text="Maximum number of retry attempts.")
    retry_delay = models.PositiveIntegerField(default=300, help_text="Delay between retries in seconds.")
    
    is_processing = models.BooleanField(default=False, help_text="Whether this email is currently being processed.")
    processed_at = models.DateTimeField(blank=True, null=True, help_text="When this email was processed.")
    
    def __str__(self):
        return f"Queue item for {self.email}"
    
    def mark_as_processing(self):
        """Mark this queue item as currently being processed"""
        self.is_processing = True
        self.save(update_fields=['is_processing'])
    
    def mark_as_processed(self):
        """Mark this queue item as processed"""
        self.is_processing = False
        self.processed_at = timezone.now()
        self.save(update_fields=['is_processing', 'processed_at'])
    
    class Meta:
        db_table = 'communications_emailqueue'
        managed = True
        verbose_name = 'Email Queue Item'
        verbose_name_plural = 'Email Queue Items'
        indexes = [
            models.Index(fields=['scheduled_at', 'is_processing']),
            models.Index(fields=['priority', 'scheduled_at']),
        ]


class EmailClick(TimestampAbstract):
    """Track email link clicks"""
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name='clicks', help_text="Email that was clicked.")
    url = models.URLField(help_text="URL that was clicked.")
    ip_address = models.GenericIPAddressField(blank=True, null=True, help_text="IP address of the user who clicked.")
    user_agent = models.TextField(blank=True, null=True, help_text="User agent string of the browser.")
    
    def __str__(self):
        return f"Click on {self.url} from {self.email}"
    
    class Meta:
        db_table = 'communications_emailclick'
        managed = True
        verbose_name = 'Email Click'
        verbose_name_plural = 'Email Clicks'


class EmailUnsubscribe(TimestampAbstract):
    """Track email unsubscribes"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_unsubscribes', help_text="User who unsubscribed.")
    email = models.ForeignKey(Email, on_delete=models.SET_NULL, null=True, blank=True, related_name='unsubscribes', help_text="Email that triggered the unsubscribe.")
    email_type = models.CharField(max_length=50, choices=EMAIL_TYPE_CHOICES, blank=True, null=True, help_text="Type of email to unsubscribe from (if specific type).")
    reason = models.TextField(blank=True, null=True, help_text="Reason provided by user for unsubscribing.")
    ip_address = models.GenericIPAddressField(blank=True, null=True, help_text="IP address when unsubscribing.")
    
    # Unsubscribe preferences
    unsubscribe_all = models.BooleanField(default=False, help_text="Whether user unsubscribed from all emails.")
    unsubscribe_marketing = models.BooleanField(default=False, help_text="Whether user unsubscribed from marketing emails.")
    unsubscribe_notifications = models.BooleanField(default=False, help_text="Whether user unsubscribed from notification emails.")
    
    def __str__(self):
        return f"{self.user.email} unsubscribed on {self.created_date}"
    
    class Meta:
        db_table = 'communications_emailunsubscribe'
        managed = True
        verbose_name = 'Email Unsubscribe'
        verbose_name_plural = 'Email Unsubscribes'
        unique_together = ['user', 'email_type']


class EmailCampaign(TimestampAbstract):
    """Manage email campaigns and bulk sending"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, help_text="Unique identifier for the campaign.")
    name = models.CharField(max_length=255, help_text="Name of the email campaign.")
    description = models.TextField(blank=True, null=True, help_text="Description of the campaign.")
    
    template = models.ForeignKey(EmailTemplate, on_delete=models.PROTECT, related_name='campaigns', help_text="Template used for this campaign.")
    
    # Targeting
    target_users = models.ManyToManyField(User, through='EmailCampaignRecipient', related_name='email_campaigns', help_text="Users targeted by this campaign.")
    
    # Campaign settings
    scheduled_at = models.DateTimeField(blank=True, null=True, help_text="When the campaign is scheduled to be sent.")
    sent_at = models.DateTimeField(blank=True, null=True, help_text="When the campaign was actually sent.")
    
    status = models.CharField(max_length=20, choices=[
        ('draft', 'Draft'),
        ('scheduled', 'Scheduled'),
        ('sending', 'Sending'),
        ('sent', 'Sent'),
        ('paused', 'Paused'),
        ('cancelled', 'Cancelled'),
    ], default='draft', help_text="Current status of the campaign.")
    
    # Analytics
    total_recipients = models.PositiveIntegerField(default=0, help_text="Total number of recipients.")
    emails_sent = models.PositiveIntegerField(default=0, help_text="Number of emails successfully sent.")
    emails_delivered = models.PositiveIntegerField(default=0, help_text="Number of emails delivered.")
    emails_opened = models.PositiveIntegerField(default=0, help_text="Number of emails opened.")
    emails_clicked = models.PositiveIntegerField(default=0, help_text="Number of emails clicked.")
    
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_campaigns', help_text="User who created this campaign.")
    
    def __str__(self):
        return self.name
    
    def get_open_rate(self):
        """Calculate email open rate as percentage"""
        if self.emails_sent == 0:
            return 0
        return round((self.emails_opened / self.emails_sent) * 100, 2)
    
    def get_click_rate(self):
        """Calculate email click rate as percentage"""
        if self.emails_sent == 0:
            return 0
        return round((self.emails_clicked / self.emails_sent) * 100, 2)
    
    def get_delivery_rate(self):
        """Calculate email delivery rate as percentage"""
        if self.emails_sent == 0:
            return 0
        return round((self.emails_delivered / self.emails_sent) * 100, 2)
    
    class Meta:
        db_table = 'communications_emailcampaign'
        managed = True
        verbose_name = 'Email Campaign'
        verbose_name_plural = 'Email Campaigns'


class EmailCampaignRecipient(TimestampAbstract):
    """Track individual recipients in email campaigns"""
    campaign = models.ForeignKey(EmailCampaign, on_delete=models.CASCADE, related_name='recipients')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    email = models.ForeignKey(Email, on_delete=models.SET_NULL, null=True, blank=True, related_name='campaign_recipients', help_text="Generated email for this recipient.")
    
    status = models.CharField(max_length=20, choices=EMAIL_STATUS_CHOICES, default='draft', help_text="Status of email for this recipient.")
    
    class Meta:
        db_table = 'communications_emailcampaignrecipient'
        managed = True
        verbose_name = 'Email Campaign Recipient'
        verbose_name_plural = 'Email Campaign Recipients'
        unique_together = ['campaign', 'user']