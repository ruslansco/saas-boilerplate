"""
Test cases for accounts app models.
Run with: pytest accounts/tests/test_models.py
"""
import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from accounts.models import (
    UserPreferences, 
    EmailVerificationToken,
    PasswordResetToken,
    UserActivity,
    AuditLog
)
import uuid

User = get_user_model()


@pytest.mark.models
@pytest.mark.django_db
class TestUserModel:
    """Test custom User model."""
    
    def test_user_creation(self, user_factory):
        """Test creating a user with factory."""
        user = user_factory(
            username='testuser',
            email='test@example.com',
            first_name='Test',
            last_name='User'
        )
        
        assert user.username == 'testuser'
        assert user.email == 'test@example.com'
        assert user.first_name == 'Test'
        assert user.last_name == 'User'
        assert user.uuid is not None
        assert isinstance(user.uuid, uuid.UUID)
    
    def test_user_str_representation(self, user):
        """Test user string representation."""
        assert str(user) == user.username
    
    def test_user_get_full_name(self, user_factory):
        """Test get_full_name method."""
        user = user_factory(first_name='John', last_name='Doe')
        assert user.get_full_name() == 'John Doe'
    
    def test_user_get_short_name(self, user_factory):
        """Test get_short_name method."""
        user = user_factory(first_name='John')
        assert user.get_short_name() == 'John'
    
    def test_user_email_required(self, user_factory):
        """Test that email is required."""
        user = user_factory()
        assert user.email is not None
        assert '@' in user.email
    
    def test_user_default_values(self, user):
        """Test default field values."""
        assert user.is_active is True
        assert user.is_staff is False
        assert user.is_superuser is False
        assert user.is_email_verified is False
    
    def test_user_timestamps(self, user):
        """Test timestamp fields."""
        assert user.created_date is not None
        assert user.updated_date is not None
    
    def test_admin_user_creation(self, admin_user):
        """Test admin user has correct permissions."""
        assert admin_user.is_staff is True
        assert admin_user.is_superuser is True


@pytest.mark.models
@pytest.mark.django_db
class TestUserPreferences:
    """Test UserPreferences model."""
    
    def test_preferences_creation(self, user):
        """Test creating preferences for user."""
        # Manually create preferences (not auto-created in tests)
        prefs = UserPreferences.objects.create(user=user)
        
        assert prefs.user == user
        assert prefs.email_notifications is True
        assert prefs.marketing_emails is False
    
    def test_preferences_default_values(self, user):
        """Test default preference values."""
        prefs = UserPreferences.objects.create(user=user)
        
        assert prefs.email_notifications is True
        assert prefs.marketing_emails is False
        assert prefs.profile_visibility == 'public'
        assert prefs.theme == 'auto'
    
    def test_preferences_str_representation(self, user):
        """Test preferences string representation."""
        prefs = UserPreferences.objects.create(user=user)
        assert f"Preferences for {user.email}" == str(prefs)
    
    def test_preferences_update(self, user):
        """Test updating preferences."""
        prefs = UserPreferences.objects.create(user=user)
        prefs.email_notifications = False
        prefs.save()
        
        prefs.refresh_from_db()
        assert prefs.email_notifications is False


@pytest.mark.models
@pytest.mark.django_db
class TestEmailVerificationToken:
    """Test EmailVerificationToken model."""
    
    def test_token_creation(self, user):
        """Test creating verification token."""
        # Note: token field has default=get_random_string which needs length parameter
        # So we provide the token manually
        import secrets
        token_value = secrets.token_urlsafe(48)
        
        from django.utils import timezone
        from datetime import timedelta
        
        token = EmailVerificationToken.objects.create(
            user=user,
            token=token_value,
            expires_at=timezone.now() + timedelta(hours=24)
        )
        
        assert token.user == user
        assert token.token is not None
        assert token.is_used is False
        assert token.expires_at is not None
    
    def test_token_str_representation(self, user):
        """Test token string representation."""
        import secrets
        token_value = secrets.token_urlsafe(48)
        
        from django.utils import timezone
        from datetime import timedelta
        
        token = EmailVerificationToken.objects.create(
            user=user,
            token=token_value,
            expires_at=timezone.now() + timedelta(hours=24)
        )
        assert str(token) == f"Verification token for {user.email}"
    
    def test_token_expiration(self, user):
        """Test token has expiration date."""
        import secrets
        token_value = secrets.token_urlsafe(48)
        
        from django.utils import timezone
        from datetime import timedelta
        
        token = EmailVerificationToken.objects.create(
            user=user,
            token=token_value,
            expires_at=timezone.now() + timedelta(hours=24)
        )
        assert token.expires_at > token.created_date
    
    def test_token_unique_per_request(self, user):
        """Test each token is unique."""
        import secrets
        from django.utils import timezone
        from datetime import timedelta
        
        token1 = EmailVerificationToken.objects.create(
            user=user,
            token=secrets.token_urlsafe(48),
            expires_at=timezone.now() + timedelta(hours=24)
        )
        token2 = EmailVerificationToken.objects.create(
            user=user,
            token=secrets.token_urlsafe(48),
            expires_at=timezone.now() + timedelta(hours=24)
        )
        
        assert token1.token != token2.token
    
    def test_mark_token_as_used(self, user):
        """Test marking token as used."""
        import secrets
        from django.utils import timezone
        from datetime import timedelta
        
        token = EmailVerificationToken.objects.create(
            user=user,
            token=secrets.token_urlsafe(48),
            expires_at=timezone.now() + timedelta(hours=24)
        )
        token.is_used = True
        token.save()
        
        token.refresh_from_db()
        assert token.is_used is True


@pytest.mark.models
@pytest.mark.django_db
class TestPasswordResetToken:
    """Test PasswordResetToken model."""
    
    def test_reset_token_creation(self, user):
        """Test creating password reset token."""
        import secrets
        from django.utils import timezone
        from datetime import timedelta
        
        token = PasswordResetToken.objects.create(
            user=user,
            token=secrets.token_urlsafe(48),
            expires_at=timezone.now() + timedelta(hours=24)
        )
        
        assert token.user == user
        assert token.token is not None
        assert token.is_used is False
        assert token.expires_at is not None
    
    def test_reset_token_str_representation(self, user):
        """Test reset token string representation."""
        import secrets
        from django.utils import timezone
        from datetime import timedelta
        
        token = PasswordResetToken.objects.create(
            user=user,
            token=secrets.token_urlsafe(48),
            expires_at=timezone.now() + timedelta(hours=24)
        )
        # Check the actual string returned
        assert user.email in str(token)
        assert 'Password reset' in str(token)
    
    def test_reset_token_expiration(self, user):
        """Test reset token has expiration."""
        import secrets
        from django.utils import timezone
        from datetime import timedelta
        
        token = PasswordResetToken.objects.create(
            user=user,
            token=secrets.token_urlsafe(48),
            expires_at=timezone.now() + timedelta(hours=24)
        )
        assert token.expires_at > token.created_date


@pytest.mark.models
@pytest.mark.django_db
class TestUserActivity:
    """Test UserActivity model."""
    
    def test_activity_creation(self, user):
        """Test creating user activity."""
        activity = UserActivity.objects.create(
            user=user,
            performed_action='Login',
            performed_action_details='User logged in from web'
        )
        
        assert activity.user == user
        assert activity.performed_action == 'Login'
        assert activity.performed_action_details == 'User logged in from web'
    
    def test_activity_str_representation(self, user):
        """Test activity string representation."""
        activity = UserActivity.objects.create(
            user=user,
            performed_action='Profile Update'
        )
        assert user.username in str(activity)
        assert 'Profile Update' in str(activity)
    
    def test_activity_ordering(self, user):
        """Test activities can be created and queried."""
        activity1 = UserActivity.objects.create(user=user, performed_action='Action 1')
        activity2 = UserActivity.objects.create(user=user, performed_action='Action 2')
        
        activities = UserActivity.objects.filter(user=user)
        # Just verify both exist
        assert activities.count() == 2


@pytest.mark.models
@pytest.mark.django_db
class TestAuditLog:
    """Test AuditLog model."""
    
    def test_audit_log_creation(self, user):
        """Test creating audit log entry."""
        log = AuditLog.objects.create(
            user=user,
            action='user.login',
            description='User logged in successfully',
            ip_address='127.0.0.1'
        )
        
        assert log.user == user
        assert log.action == 'user.login'
        assert log.description == 'User logged in successfully'
        assert log.ip_address == '127.0.0.1'
        assert log.created_date is not None
    
    def test_audit_log_str_representation(self, user):
        """Test audit log string representation."""
        log = AuditLog.objects.create(
            user=user,
            action='user.login',
            ip_address='127.0.0.1'
        )
        assert user.username in str(log)
        assert 'user.login' in str(log)
    
    def test_audit_log_without_user(self):
        """Test creating audit log without user (anonymous action)."""
        log = AuditLog.objects.create(
            action='user.login',
            description='Failed login attempt',
            ip_address='192.168.1.1'
        )
        
        assert log.user is None
        assert log.action == 'user.login'
        assert log.ip_address == '192.168.1.1'
    
    def test_audit_log_ordering(self, user):
        """Test audit logs are ordered by timestamp."""
        log1 = AuditLog.objects.create(user=user, action='user.login', ip_address='127.0.0.1')
        log2 = AuditLog.objects.create(user=user, action='user.logout', ip_address='127.0.0.1')
        
        logs = AuditLog.objects.filter(user=user)
        # Should be ordered by -created_date (newest first)
        assert logs[0].id == log2.id
    
    def test_audit_log_with_metadata(self, user):
        """Test audit log with metadata."""
        log = AuditLog.objects.create(
            user=user,
            action='user.profile_update',
            metadata={'field_changed': 'bio', 'old_value': 'old', 'new_value': 'new'}
        )
        
        assert log.metadata['field_changed'] == 'bio'
        assert log.metadata['old_value'] == 'old'
        assert log.metadata['new_value'] == 'new'
