"""
Email service for App Name application
Handles email template rendering, sending, and tracking
"""
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template import Template, Context
from django.template.loader import render_to_string
from django.utils import timezone
from django.urls import reverse
from django.contrib.sites.models import Site
import logging
import json
from typing import Dict, Any, Optional, List
from .models import (
    Email, EmailTemplate, EmailQueue, EmailClick, 
    EmailUnsubscribe
)
from accounts.models import User #Project, Notification

logger = logging.getLogger(__name__)


class EmailService:
    """Main email service class for handling all email operations"""
    
    def __init__(self):
        self.default_from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'hello@appname.com')
        self.default_from_name = getattr(settings, 'DEFAULT_FROM_NAME', 'App Name Team')
    
    def get_template(self, email_type: str) -> Optional[EmailTemplate]:
        """Get the active template for a given email type"""
        try:
            return EmailTemplate.objects.filter(
                email_type=email_type,
                is_active=True,
                is_default=True
            ).first() or EmailTemplate.objects.filter(
                email_type=email_type,
                is_active=True
            ).first()
        except EmailTemplate.DoesNotExist:
            logger.warning(f"No template found for email type: {email_type}")
            return None
    
    def render_template(self, template: EmailTemplate, context: Dict[str, Any]) -> Dict[str, str]:
        """Render email template with given context"""
        try:
            # Add common context variables
            context.update({
                'site_name': 'App Name',
                'site_url': self._get_site_url(),
                'current_year': timezone.now().year,
            })
            
            # Render subject
            subject_template = Template(template.subject_template)
            subject = subject_template.render(Context(context))
            
            # Render HTML content from database template
            html_template = Template(template.html_template)
            html_content = html_template.render(Context(context))
            
            # Render text content if available
            text_content = None
            if template.text_template:
                text_template = Template(template.text_template)
                text_content = text_template.render(Context(context))
            
            return {
                'subject': subject,
                'html_content': html_content,
                'text_content': text_content,
            }
        except Exception as e:
            logger.error(f"Error rendering template {template.slug}: {str(e)}")
            raise
    
    def create_email(
        self,
        email_type: str,
        recipient: User,
        context: Dict[str, Any],
        priority: str = 'normal',
        scheduled_at: Optional[timezone.datetime] = None,
        #related_notification: Optional[Notification] = None
    ) -> Email:
        """Create an email record"""
        template = self.get_template(email_type)
        if not template:
            raise ValueError(f"No template found for email type: {email_type}")
        
        # Render template
        rendered = self.render_template(template, context)
        
        # Create JSON-serializable context for storage
        serializable_context = self._make_context_serializable(context)
        
        # Create email record
        email = Email.objects.create(
            email_type=email_type,
            template=template,
            recipient=recipient,
            to_email=recipient.email,
            to_name=f"{recipient.first_name} {recipient.last_name}".strip() or recipient.username,
            from_email=template.from_email,
            from_name=template.from_name,
            reply_to=template.reply_to,
            subject=rendered['subject'],
            html_content=rendered['html_content'],
            text_content=rendered['text_content'],
            priority=priority,
            scheduled_at=scheduled_at,
            context_data=serializable_context,
            #related_notification=related_notification,
        )
        
        # Increment template usage
        template.increment_usage()
        
        return email
    
    def _make_context_serializable(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Convert context to JSON-serializable format"""
        serializable = {}
        for key, value in context.items():
            if hasattr(value, '_meta'):  # Django model instance
                if hasattr(value, 'pk'):
                    serializable[key] = {
                        '_model': f"{value._meta.app_label}.{value._meta.model_name}",
                        '_pk': value.pk,
                        '_str': str(value)
                    }
                else:
                    serializable[key] = str(value)
            elif isinstance(value, (str, int, float, bool, list, dict, type(None))):
                serializable[key] = value
            else:
                serializable[key] = str(value)
        return serializable
    
    def send_email(self, email: Email, immediate: bool = False) -> bool:
        """Send an email (immediately or queue it)"""
        if immediate:
            return self._send_email_now(email)
        else:
            return self._queue_email(email)
    
    def _send_email_now(self, email: Email) -> bool:
        """Send email immediately"""
        try:
            # Create email message
            msg = EmailMultiAlternatives(
                subject=email.subject,
                body=email.text_content or self._html_to_text(email.html_content),
                from_email=f"{email.from_name} <{email.from_email}>",
                to=[email.to_email],
                reply_to=[email.reply_to] if email.reply_to else None,
            )
            
            # Add HTML content
            if email.html_content:
                msg.attach_alternative(email.html_content, "text/html")
            
            # Add attachments
            for attachment in email.attachments.all():
                msg.attach_file(attachment.file_path.path)
            
            # Send email
            msg.send()
            
            # Update email status
            email.mark_as_sent()
            logger.info(f"Email {email.uuid} sent successfully to {email.to_email}")
            
            return True
            
        except Exception as e:
            error_message = str(e)
            email.mark_as_failed(error_message)
            logger.error(f"Failed to send email {email.uuid}: {error_message}")
            return False
    
    def _queue_email(self, email: Email) -> bool:
        """Add email to queue for later sending"""
        try:
            EmailQueue.objects.create(
                email=email,
                priority=email.priority,
                scheduled_at=email.scheduled_at or timezone.now(),
            )
            logger.info(f"Email {email.uuid} queued for sending")
            return True
        except Exception as e:
            logger.error(f"Failed to queue email {email.uuid}: {str(e)}")
            return False
    
    def _html_to_text(self, html_content: str) -> str:
        """Convert HTML to plain text (basic implementation)"""
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html_content, 'html.parser')
            return soup.get_text()
        except ImportError:
            # Fallback: simple HTML tag removal
            import re
            return re.sub('<[^<]+?>', '', html_content)
    
    def _get_site_url(self) -> str:
        """Get the site URL"""
        try:
            site = Site.objects.get_current()
            protocol = 'https' if getattr(settings, 'USE_TLS', True) else 'http'
            return f"{protocol}://{site.domain}"
        except:
            return getattr(settings, 'SITE_URL', 'https://appname.com')
    
    # Convenience methods for specific email types
    def send_welcome_email(self, user: User) -> bool:
        """Send welcome email to new user"""
        try:
            context = {
                'user': user,
                'login_url': self._get_site_url() + reverse('accounts:auth_signin'),
            }
            email = self.create_email('welcome', user, context, priority='high')
            return self.send_email(email)
        except ValueError as e:
            logger.error(f"Failed to send welcome email - template not found: {str(e)}")
            # Create a notification as fallback
            try:
                user.create_notification(
                    'system',
                    'Welcome to App Name!',
                    'Welcome to App Name! Your account has been successfully created. Start exploring our platform and discover all the amazing features we have to offer.',
                    link="/dashboard/"
                )
                logger.info(f"Created welcome notification for user {user.email} as email fallback")
                return True
            except Exception as notification_error:
                logger.error(f"Failed to create welcome notification: {str(notification_error)}")
                return False
        except Exception as e:
            logger.error(f"Unexpected error sending welcome email: {str(e)}")
            return False
    
    def send_email_verification(self, user: User, verification_url: str) -> bool:
        """Send email verification email"""
        context = {
            'user': user,
            'verification_url': verification_url,
        }
        email = self.create_email('email_verification', user, context, priority='high')
        return self.send_email(email, immediate=True)
    
    def send_password_reset(self, user: User, reset_url: str, request_ip: str = None) -> bool:
        """Send password reset email"""
        context = {
            'user': user,
            'reset_url': reset_url,
            'reset_time': timezone.now(),
            'request_ip': request_ip,
        }
        email = self.create_email('password_reset', user, context, priority='high')
        return self.send_email(email, immediate=True)
    """ 
    def send_project_created_email(self, project: Project) -> bool:
        # Send email when project is created
        context = {
            'user': project.owner,
            'project': project,
            'project_url': self._get_site_url() + reverse('gendmv:project_detail', kwargs={'uuid': project.uuid}),
        }
        email = self.create_email('project_created', project.owner, context, related_project=project)
        return self.send_email(email)

    def send_project_submitted_email(self, project: Project) -> bool:
        # Send email when project is submitted
        context = {
            'user': project.owner,
            'project': project,
            'project_url': self._get_site_url() + reverse('gendmv:project_detail', kwargs={'uuid': project.uuid}),
            'estimated_completion': project.target_launch_date,
        }
        email = self.create_email('project_submitted', project.owner, context, related_project=project)
        return self.send_email(email)
    
    def send_project_notification(
        self,
        project: Project,
        notification_type: str,
        message: str = None,
        **kwargs
    ) -> bool:
        # Send project-related notification email
        context = {
            'user': project.owner,
            'project': project,
            'notification_type': notification_type,
            'message': message,
            'project_url': self._get_site_url() + reverse('gendmv:project_detail', kwargs={'uuid': project.uuid}),
            **kwargs
        }
        email = self.create_email('project_notification', project.owner, context, related_project=project)
        return self.send_email(email)
    """
    def send_contact_response(self, contact_data: Dict[str, Any]) -> bool:
        """Send automatic response to contact form submission"""
        # Create a temporary user object for email if user doesn't exist
        try:
            user = User.objects.get(email=contact_data['email'])
        except User.DoesNotExist:
            # Create a temporary user object for the email context
            user = type('TempUser', (), {
                'email': contact_data['email'],
                'first_name': contact_data.get('name', '').split(' ')[0] if contact_data.get('name') else '',
                'last_name': ' '.join(contact_data.get('name', '').split(' ')[1:]) if contact_data.get('name') else '',
            })()
        
        context = {
            'user': user,
            'contact': contact_data,
        }
        
        # Create email manually since we might not have a User instance
        template = self.get_template('contact_response')
        if not template:
            return False
        
        rendered = self.render_template(template, context)
        
        try:
            msg = EmailMultiAlternatives(
                subject=rendered['subject'],
                body=rendered['text_content'] or self._html_to_text(rendered['html_content']),
                from_email=f"{template.from_name} <{template.from_email}>",
                to=[contact_data['email']],
                reply_to=[template.reply_to] if template.reply_to else None,
            )
            
            if rendered['html_content']:
                msg.attach_alternative(rendered['html_content'], "text/html")
            
            msg.send()
            template.increment_usage()
            
            logger.info(f"Contact response email sent to {contact_data['email']}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send contact response email: {str(e)}")
            return False
    
    def send_security_alert(
        self,
        user: User,
        alert_type: str,
        context_data: Dict[str, Any]
    ) -> bool:
        """Send security alert email"""
        context = {
            'user': user,
            'alert_type': alert_type,
            **context_data
        }
        email = self.create_email('security_alert', user, context, priority='high')
        return self.send_email(email, immediate=True)
    
    def track_email_open(self, email_uuid: str, request) -> bool:
        """Track email open"""
        try:
            email = Email.objects.get(uuid=email_uuid)
            email.mark_as_opened()
            return True
        except Email.DoesNotExist:
            return False
    
    def track_email_click(self, email_uuid: str, url: str, request) -> bool:
        """Track email click"""
        try:
            email = Email.objects.get(uuid=email_uuid)
            email.mark_as_clicked()
            
            # Record click details
            EmailClick.objects.create(
                email=email,
                url=url,
                ip_address=self._get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
            )
            return True
        except Email.DoesNotExist:
            return False
    
    def unsubscribe_user(
        self,
        email_uuid: str,
        email_type: str = None,
        reason: str = None,
        request=None
    ) -> bool:
        """Handle user unsubscribe"""
        try:
            email = Email.objects.get(uuid=email_uuid)
            user = email.recipient
            
            # Create unsubscribe record
            EmailUnsubscribe.objects.get_or_create(
                user=user,
                email_type=email_type or email.email_type,
                defaults={
                    'email': email,
                    'reason': reason,
                    'ip_address': self._get_client_ip(request) if request else None,
                    'unsubscribe_marketing': email_type in ['newsletter', 'promotional'] if email_type else True,
                    'unsubscribe_notifications': email_type in ['project_notification'] if email_type else False,
                    'unsubscribe_all': email_type is None,
                }
            )
            
            # Update email status
            email.status = 'unsubscribed'
            email.unsubscribed_at = timezone.now()
            email.save(update_fields=['status', 'unsubscribed_at'])
            
            return True
        except Email.DoesNotExist:
            return False
    
    def _get_client_ip(self, request) -> str:
        """Get client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


# Global email service instance
email_service = EmailService()


# Convenience functions
def send_welcome_email(user: User) -> bool:
    return email_service.send_welcome_email(user)

def send_email_verification(user: User, verification_url: str) -> bool:
    return email_service.send_email_verification(user, verification_url)

def send_password_reset(user: User, reset_url: str, request_ip: str = None) -> bool:
    return email_service.send_password_reset(user, reset_url, request_ip)
"""
def send_project_created_email(project: Project) -> bool:
    return email_service.send_project_created_email(project)

def send_project_submitted_email(project: Project) -> bool:
    return email_service.send_project_submitted_email(project)
"""
def send_contact_response(contact_data: Dict[str, Any]) -> bool:
    return email_service.send_contact_response(contact_data)

def send_security_alert(user: User, alert_type: str, context_data: Dict[str, Any]) -> bool:
    return email_service.send_security_alert(user, alert_type, context_data)
