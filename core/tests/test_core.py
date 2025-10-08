"""
Example tests for core app.
Run with: pytest core/tests/
"""
import pytest
from django.conf import settings


@pytest.mark.unit
class TestSettings:
    """Test Django settings configuration."""
    
    def test_app_name_configured(self):
        """Test that APP_NAME is configured."""
        assert hasattr(settings, 'APP_NAME')
        assert settings.APP_NAME != ''
    
    def test_app_domain_configured(self):
        """Test that APP_DOMAIN is configured."""
        assert hasattr(settings, 'APP_DOMAIN')
        assert settings.APP_DOMAIN != ''
    
    def test_debug_setting(self):
        """Test DEBUG setting exists."""
        assert hasattr(settings, 'DEBUG')
        assert isinstance(settings.DEBUG, bool)


@pytest.mark.django_db
class TestTimestampAbstract:
    """Test TimestampAbstract model."""
    
    def test_timestamp_abstract_fields(self):
        """Test that TimestampAbstract has required fields."""
        from core.models import TimestampAbstract
        
        # Check fields exist
        assert hasattr(TimestampAbstract, 'created_date')
        assert hasattr(TimestampAbstract, 'updated_date')
