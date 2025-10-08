from django.db import models
from django.utils import timezone
import uuid

from core.models import TimestampAbstract
from accounts.models import User
from .choices import EMAIL_TYPE_CHOICES, EMAIL_STATUS_CHOICES, SUPPORT_TICKET_CATEGORY_CHOICES, SUPPORT_TICKET_PRIORITY_CHOICES, SUPPORT_TICKET_STATUS_CHOICES


# Custom Manager for email analytics
class EmailLogManager(models.Manager):
    def get_stats(self, email_type=None, days=30):
        """Get email statistics for admin dashboard"""
        from datetime import timedelta
        
        queryset = self.filter(
            sent_at__gte=timezone.now() - timedelta(days=days)
        )
        
        if email_type:
            queryset = queryset.filter(email_type=email_type)
        
        total = queryset.count()
        if total == 0:
            return {'sent': 0, 'delivered': 0, 'opened': 0, 'clicked': 0}
        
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


# --- Simplified Email Models for Admin Tracking ---

class EmailLog(TimestampAbstract):
    """Simple email logging for admin tracking and analytics"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    
    # Email metadata
    email_type = models.CharField(max_length=50, choices=EMAIL_TYPE_CHOICES, help_text="Type of email sent")
    
    # Recipient information  
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_logs')
    to_email = models.EmailField(help_text="Email address where the email was sent")
    to_name = models.CharField(max_length=255, blank=True, null=True)
    
    # Email content
    subject = models.CharField(max_length=255, help_text="Email subject line")
    
    # Email status and delivery
    status = models.CharField(max_length=20, choices=EMAIL_STATUS_CHOICES, default='sent')
    
    # Timestamps
    sent_at = models.DateTimeField(auto_now_add=True, help_text="When the email was sent")
    delivered_at = models.DateTimeField(blank=True, null=True, help_text="When the email was delivered")
    opened_at = models.DateTimeField(blank=True, null=True, help_text="When the email was first opened")
    clicked_at = models.DateTimeField(blank=True, null=True, help_text="When links in the email were first clicked")
    
    # Error handling
    error_message = models.TextField(blank=True, null=True, help_text="Error message if email sending failed")
    
    # External service integration
    external_id = models.CharField(max_length=255, blank=True, null=True, help_text="ID from external email service")
    
    # Custom manager
    objects = EmailLogManager()
    
    def __str__(self):
        return f"{self.get_email_type_display()} to {self.to_email} - {self.status}"
    
    def mark_as_delivered(self):
        """Mark email as delivered"""
        self.status = 'delivered'
        self.delivered_at = timezone.now()
        self.save(update_fields=['status', 'delivered_at'])
    
    def mark_as_opened(self):
        """Mark email as opened"""
        if not self.opened_at:
            self.opened_at = timezone.now()
            self.status = 'opened' 
            self.save(update_fields=['status', 'opened_at'])
    
    def mark_as_clicked(self):
        """Mark email as clicked"""
        if not self.clicked_at:
            self.clicked_at = timezone.now()
            self.status = 'clicked'
            self.save(update_fields=['status', 'clicked_at'])
    
    class Meta:
        db_table = 'communications_emaillog'
        verbose_name = 'Email Log'
        verbose_name_plural = 'Email Logs'
        indexes = [
            models.Index(fields=['recipient', 'status']),
            models.Index(fields=['email_type', 'status']),
            models.Index(fields=['sent_at']),
        ]


class EmailClick(TimestampAbstract):
    """Track email link clicks for analytics"""
    email_log = models.ForeignKey(EmailLog, on_delete=models.CASCADE, related_name='clicks')
    url = models.URLField(help_text="URL that was clicked")
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"Click on {self.url} from {self.email_log}"
    
    class Meta:
        db_table = 'communications_emailclick'
        verbose_name = 'Email Click'
        verbose_name_plural = 'Email Clicks'


class EmailUnsubscribe(TimestampAbstract):
    """Track email unsubscribes"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_unsubscribes')
    email_log = models.ForeignKey(EmailLog, on_delete=models.SET_NULL, null=True, blank=True, related_name='unsubscribes')
    email_type = models.CharField(max_length=50, choices=EMAIL_TYPE_CHOICES, blank=True, null=True)
    reason = models.TextField(blank=True, null=True, help_text="Reason provided by user for unsubscribing")
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    
    # Unsubscribe preferences
    unsubscribe_all = models.BooleanField(default=False)
    unsubscribe_marketing = models.BooleanField(default=False) 
    unsubscribe_notifications = models.BooleanField(default=False)
    
    def __str__(self):
        return f"{self.user.email} unsubscribed on {self.created_date}"
    
    class Meta:
        db_table = 'communications_emailunsubscribe'
        verbose_name = 'Email Unsubscribe'
        verbose_name_plural = 'Email Unsubscribes'
        unique_together = ['user', 'email_type']


# --- Support Ticket Models (if needed) ---
class SupportTicket(TimestampAbstract):
    """Customer support tickets"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    ticket_number = models.CharField(max_length=20, unique=True, editable=False)
    
    # User information
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='support_tickets')
    email = models.EmailField(help_text="Contact email for this ticket")
    name = models.CharField(max_length=255, help_text="Contact name")
    
    # Ticket details
    category = models.CharField(max_length=50, choices=SUPPORT_TICKET_CATEGORY_CHOICES)
    priority = models.CharField(max_length=20, choices=SUPPORT_TICKET_PRIORITY_CHOICES, default='normal')
    status = models.CharField(max_length=20, choices=SUPPORT_TICKET_STATUS_CHOICES, default='open')
    
    subject = models.CharField(max_length=255)
    description = models.TextField()
    
    # Assignment
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_tickets')
    
    # Resolution
    resolution = models.TextField(blank=True, null=True)
    resolved_at = models.DateTimeField(blank=True, null=True)
    
    def save(self, *args, **kwargs):
        if not self.ticket_number:
            # Generate unique ticket number
            import random
            import string
            self.ticket_number = 'T' + ''.join(random.choices(string.digits, k=8))
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.ticket_number} - {self.subject}"
    
    class Meta:
        db_table = 'communications_supportticket'
        verbose_name = 'Support Ticket'
        verbose_name_plural = 'Support Tickets'
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['status', 'priority']),
            models.Index(fields=['created_date']),
        ]

class SupportTicketAttachment(TimestampAbstract):
    """File attachments for support tickets"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, help_text="Unique identifier for the attachment.")
    
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name='attachments', help_text="Support ticket this attachment belongs to.")
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, help_text="User who uploaded this attachment.")
    
    file = models.FileField(upload_to='support_attachments/%Y/%m/', help_text="Uploaded file.")
    filename = models.CharField(max_length=255, help_text="Original filename of the uploaded file.")
    file_size = models.BigIntegerField(help_text="Size of the file in bytes.")
    content_type = models.CharField(max_length=100, help_text="MIME type of the file.")
    
    def __str__(self):
        return f"{self.filename} ({self.ticket.ticket_number})"
    
    class Meta:
        db_table = 'communications_ticketattachment'
        managed = True
        verbose_name = 'Support Ticket Attachment'
        verbose_name_plural = 'Support Ticket Attachments'

