"""
Example tests for communications app email tasks.
Run with: pytest communications/tests/
"""
import pytest
from django.conf import settings


@pytest.mark.email
@pytest.mark.unit
class TestEmailContext:
    """Test email context helper function."""
    
    def test_get_email_context(self):
        """Test that get_email_context returns correct variables."""
        from communications.tasks import get_email_context
        
        context = get_email_context()
        
        # Check all required context variables are present
        assert 'APP_NAME' in context
        assert 'APP_DOMAIN' in context
        assert 'APP_TITLE' in context
        assert 'APP_VERSION' in context
        
        # Check values match settings
        assert context['APP_NAME'] == settings.APP_NAME
        assert context['APP_DOMAIN'] == settings.APP_DOMAIN
        assert context['APP_TITLE'] == settings.APP_TITLE
        assert context['APP_VERSION'] == settings.APP_VERSION


@pytest.mark.email
@pytest.mark.django_db
class TestEmailTasks:
    """Test email sending tasks."""
    
    def test_send_verification_email(self, user, mailoutbox):
        """Test verification email sending."""
        from communications.tasks import _send_verification_email_core
        
        # Call the function
        result = _send_verification_email_core(
            user.email,
            user.get_full_name() or user.username,
            'test-uid',
            'test-token',
            settings.APP_DOMAIN
        )
        
        # Verify email was sent
        assert result is True
        assert len(mailoutbox) == 1
        assert mailoutbox[0].to == [user.email]
    
    def test_send_password_reset_email(self, user, mailoutbox):
        """Test password reset email sending."""
        from communications.tasks import _send_password_reset_email_core
        
        # Call the function
        result = _send_password_reset_email_core(
            user.email,
            user.get_full_name() or user.username,
            'test-uid',
            'test-token',
            settings.APP_DOMAIN
        )
        
        # Verify email was sent
        assert result is True
        assert len(mailoutbox) == 1
        assert mailoutbox[0].to == [user.email]
    
    def test_send_welcome_email(self, user, mailoutbox):
        """Test welcome email sending."""
        from communications.tasks import _send_welcome_email_core
        
        # Call the function
        result = _send_welcome_email_core(
            user.email,
            user.get_full_name() or user.username,
            settings.APP_DOMAIN
        )
        
        # Verify email was sent
        assert result is True
        assert len(mailoutbox) == 1
        assert mailoutbox[0].to == [user.email]


@pytest.mark.email
@pytest.mark.unit
class TestEmailLogging:
    """Test email logging functionality."""
    
    def test_log_email_sent(self):
        """Test email logging helper."""
        from communications.tasks import log_email_sent
        
        # Should not raise any errors
        log_email_sent(
            'verification',
            'test@example.com',
            'Test User',
            'Verify your email',
            'sent'
        )
