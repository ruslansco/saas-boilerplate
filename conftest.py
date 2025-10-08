"""
Pytest configuration and shared fixtures.
This file is automatically loaded by pytest.
"""
import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client
import factory
from faker import Faker

User = get_user_model()
fake = Faker()


# ========================
# Pytest Configuration
# ========================

def pytest_configure(config):
    """Configure pytest with custom settings."""
    # Ensure test settings
    settings.DEBUG = False
    settings.CELERY_TASK_ALWAYS_EAGER = True  # Run tasks synchronously in tests
    settings.CELERY_TASK_EAGER_PROPAGATES = True  # Propagate exceptions
    
    # Use in-memory email backend for tests
    settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
    
    # Disable migrations for faster tests (optional)
    # settings.MIGRATION_MODULES = {
    #     'accounts': None,
    #     'communications': None,
    #     'core': None,
    # }


# ========================
# Database Fixtures
# ========================

@pytest.fixture
def db_access(db):
    """Provide database access to tests."""
    return db


# ========================
# User Fixtures
# ========================

@pytest.fixture
def user_factory(db):
    """Factory for creating test users."""
    def create_user(**kwargs):
        defaults = {
            'email': fake.email(),
            'username': fake.user_name(),
            'first_name': fake.first_name(),
            'last_name': fake.last_name(),
            'is_active': True,
            'is_staff': False,
            'is_superuser': False,
        }
        defaults.update(kwargs)
        
        # Handle password separately
        password = defaults.pop('password', 'testpass123')
        user = User.objects.create_user(**defaults)
        user.set_password(password)
        user.save()
        
        return user
    
    return create_user


@pytest.fixture
def user(user_factory):
    """Create a regular test user."""
    return user_factory()


@pytest.fixture
def admin_user(user_factory):
    """Create an admin test user."""
    return user_factory(
        is_staff=True,
        is_superuser=True,
        email='admin@test.com',
        username='admin'
    )


@pytest.fixture
def users(user_factory):
    """Create multiple test users."""
    return [user_factory() for _ in range(3)]


# ========================
# Client Fixtures
# ========================

@pytest.fixture
def client():
    """Provide Django test client."""
    return Client()


@pytest.fixture
def authenticated_client(client, user):
    """Provide authenticated Django test client."""
    client.force_login(user)
    return client


@pytest.fixture
def admin_client(client, admin_user):
    """Provide admin authenticated Django test client."""
    client.force_login(admin_user)
    return client


# ========================
# Request Fixtures
# ========================

@pytest.fixture
def request_factory():
    """Provide Django request factory."""
    from django.test import RequestFactory
    return RequestFactory()


@pytest.fixture
def mock_request(request_factory, user):
    """Create a mock request with authenticated user."""
    request = request_factory.get('/')
    request.user = user
    request.META['REMOTE_ADDR'] = '127.0.0.1'
    request.META['HTTP_USER_AGENT'] = 'Mozilla/5.0 Test Browser'
    return request


# ========================
# Email Fixtures
# ========================

@pytest.fixture
def mailoutbox():
    """Provide access to Django's test email outbox."""
    from django.core import mail
    mail.outbox = []
    return mail.outbox


# ========================
# Settings Fixtures
# ========================

@pytest.fixture
def temp_media_root(tmp_path, settings):
    """Use temporary directory for media files during tests."""
    settings.MEDIA_ROOT = tmp_path / 'media'
    settings.MEDIA_ROOT.mkdir()
    return settings.MEDIA_ROOT


# ========================
# Celery Fixtures
# ========================

@pytest.fixture
def celery_config():
    """Configure Celery for testing."""
    return {
        'task_always_eager': True,
        'task_eager_propagates': True,
    }


# ========================
# Fake Data Fixtures
# ========================

@pytest.fixture
def fake_data():
    """Provide Faker instance for generating test data."""
    return fake


# ========================
# Cleanup Fixtures
# ========================

@pytest.fixture(autouse=True)
def clear_cache():
    """Clear Django cache before each test."""
    from django.core.cache import cache
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def reset_sequences(db):
    """Reset database sequences after each test."""
    yield
    # Reset sequences if needed
    # This helps maintain consistent test data


# ========================
# Mocking Fixtures
# ========================

@pytest.fixture
def mock_redis(mocker):
    """Mock Redis for testing without Redis server."""
    mock = mocker.patch('redis.Redis')
    return mock


@pytest.fixture
def mock_celery(mocker):
    """Mock Celery tasks for testing without Celery."""
    mock = mocker.patch('celery.app.task.Task.apply_async')
    return mock


@pytest.fixture
def mock_requests(mocker):
    """Mock HTTP requests for testing external APIs."""
    mock = mocker.patch('requests.get')
    return mock


# ========================
# Helper Functions
# ========================

@pytest.fixture
def create_temp_image():
    """Create temporary test image."""
    from PIL import Image
    from io import BytesIO
    from django.core.files.uploadedfile import SimpleUploadedFile
    
    def _create_image(filename='test.jpg', size=(100, 100), color='red'):
        """Create a test image file."""
        image = Image.new('RGB', size, color)
        img_io = BytesIO()
        image.save(img_io, format='JPEG')
        img_io.seek(0)
        
        return SimpleUploadedFile(
            filename,
            img_io.read(),
            content_type='image/jpeg'
        )
    
    return _create_image


# ========================
# Pytest Markers
# ========================

# Mark tests that require database
pytest_mark_django_db = pytest.mark.django_db

# Mark slow tests
pytest_mark_slow = pytest.mark.slow

# Mark tests that require Celery
pytest_mark_celery = pytest.mark.celery

# Mark tests that require external services
pytest_mark_integration = pytest.mark.integration
