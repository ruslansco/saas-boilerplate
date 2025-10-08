# Django SaaS Boilerplate

## Overview
A production-ready Django-based Software as a Service (SaaS) boilerplate designed to accelerate the development of subscription-based web applications. Built with modern tooling, comprehensive authentication, and extensible architecture.

## Features

### Authentication & Security
- Custom User model with UUID primary keys
- Google OAuth 2.0 integration
- Email verification system
- Password reset flow (forgotten passwords)
- Password change for authenticated users
- Activity tracking and audit logs
- IP-based geolocation tracking
- Comprehensive security middleware

### User Experience
- Modern Tailwind CSS 3.4.1 design system with slate color palette
- Alpine.js for reactive components
- Dark/light theme support
- Responsive mobile-first design
- AJAX-enabled forms with real-time validation
- Profile management with image upload and compression

### Email System
- Celery async task processing with fallback
- Email templates for verification, password reset, password change, and alerts
- Redis-backed task queue
- Automatic email sending with retry logic

### Development Tools
- django-tailwind for CSS compilation
- django-browser-reload for live updates
- Comprehensive logging system with file rotation
- Environment-based configuration
- Clean architecture with service layer pattern

## Requirements
- Python 3.10+
- Django 4.x
- PostgreSQL (recommended for production)
- Redis (for Celery and caching)
- Node.js (for Tailwind CSS compilation)

## Installation

### 1. Clone the repository
```bash
git clone <repository-url>
cd saas-boilerplate
```

### 2. Create and activate virtual environment
```bash
python -m venv venv
source venv/bin/activate  # On macOS/Linux
# venv\Scripts\activate  # On Windows
```

### 3. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 4. Install Tailwind CSS dependencies
```bash
python manage.py tailwind install
```

### 5. Configure environment variables
```bash
cp .env.example .env
# Edit .env with your settings (see Configuration section)
```

### 6. Run migrations
```bash
python manage.py migrate
```

### 7. Create superuser
```bash
python manage.py createsuperuser
```

### 8. Run development server
In one terminal:
```bash
python manage.py runserver
```

In another terminal (for Tailwind CSS):
```bash
python manage.py tailwind start
```

In a third terminal (for Celery):
```bash
celery -A core worker -l info
```

## Configuration

### Environment Variables (.env)
Key settings required in your `.env` file:

#### Core Settings
```env
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
ENVIRONMENT=development
```

#### Application
```env
APP_NAME=Your App Name
APP_DOMAIN=yourdomain.com
APP_TITLE=Your App - SaaS Platform
APP_VERSION=1.0.0
```

#### Database
```env
DB_ENGINE=django.db.backends.postgresql
DB_NAME=your_db_name
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_HOST=localhost
DB_PORT=5432
```

#### Email
```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@example.com
EMAIL_HOST_PASSWORD=your-app-password
```

#### Google OAuth
```env
GOOGLE_OAUTH_CLIENT_ID=your-client-id
GOOGLE_OAUTH_CLIENT_SECRET=your-client-secret
```

#### Celery & Redis
```env
CELERY_BROKER_URL=redis://localhost:6379/0
```

#### Security
```env
GOOGLE_RECAPTCHA_SITE_KEY=your-site-key
GOOGLE_RECAPTCHA_SECRET_KEY=your-secret-key
```

## Project Structure
```
saas-boilerplate/
├── accounts/              # User authentication and profile management
│   ├── templates/         # Account-related templates
│   ├── models.py          # User, UserPreferences, EmailVerificationToken, etc.
│   ├── views.py           # Authentication views (signup, signin, password management)
│   ├── forms.py           # Form validation (SignInForm, ChangePasswordForm, etc.)
│   └── tasks.py           # Background tasks for emails
├── communications/        # Email service and notifications
│   ├── tasks.py           # Email sending tasks
│   └── service.py         # Email service layer
├── core/                  # Core application logic
│   ├── models.py          # Base models (TimestampAbstract)
│   ├── context_processors.py  # Global template variables
│   └── celery.py          # Celery configuration
├── conf/                  # Django settings and configuration
│   ├── settings.py        # Main settings file
│   ├── urls.py            # URL routing
│   └── wsgi.py/asgi.py    # Server configurations
├── theme/                 # Tailwind CSS theme
│   ├── static/            # Compiled CSS/JS
│   └── static_src/        # Source files for Tailwind
├── templates/             # Shared templates
│   ├── base.html          # Base template
│   ├── components/        # Reusable UI components
│   └── emails/            # Email templates
├── logs/                  # Application logs with automatic rotation
├── media/                 # User uploaded files
└── manage.py              # Django management script
```

## Usage

### Access Points
- Main site: http://localhost:8000
- Admin panel: http://localhost:8000/admin
- User profile: http://localhost:8000/accounts/me/
- Sign up: http://localhost:8000/accounts/signup/
- Sign in: http://localhost:8000/accounts/signin/

### Key Features

#### Password Management
- **Password Reset**: For users who forgot their password (token-based, no login required)
  - URL: `/accounts/auth/password-reset/`
  - Uses `SetPasswordForm` and email tokens
  
- **Password Change**: For authenticated users who know their current password
  - URL: `/accounts/me/change-password/`
  - Uses `ChangePasswordForm` with current password verification
  - Includes real-time password strength indicator

#### Profile Management
- View profile: Personal information, activity logs, security settings
- Update profile: Name, bio, location, social media
- Image upload: Automatic compression (85% quality, max 2048x2048px)
- Activity tracking: Login history, page visits, IP geolocation

#### Email Notifications
Automatic emails sent for:
- Email verification
- Password reset requests
- Password change confirmations
- Welcome messages
- Login alerts from new locations

## Testing

### Quick Start
```bash
# Install testing dependencies
pip install -r requirements-dev.txt

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov

# Generate HTML coverage report
pytest --cov --cov-report=html
# Open htmlcov/index.html in browser
```

### Test Organization
Tests are organized in `tests/` folders within each app:
- `accounts/tests/` - Authentication and profile tests
- `communications/tests/` - Email and notification tests  
- `core/tests/` - Core functionality tests

### Run Specific Tests
```bash
# Run specific app tests
pytest accounts/tests/
pytest communications/tests/
pytest core/tests/

# Run specific test file
pytest accounts/tests/test_email_context.py

# Run specific test
pytest accounts/tests/test_email_context.py::test_get_email_context

# Run tests by marker
pytest -m unit          # Fast unit tests
pytest -m integration   # Integration tests
pytest -m email         # Email-related tests
pytest -m django_db     # Database tests

# Run tests in parallel (faster)
pytest -n auto
```

### Current Coverage
- **Total:** 35% code coverage
- **13 tests** passing
- **Execution time:** ~1.67s

For comprehensive testing documentation, see `TESTING.md`

## Development

### Logging
View logs in real-time:
```bash
tail -f logs/accounts.log
tail -f logs/errors.log
```

Search logs:
```bash
grep "ERROR" logs/*.log
grep "user@example.com" logs/accounts.log
```

### Making Changes
See `.github/instructions/copilot-instructions.md` for comprehensive development guidelines including:
- Naming conventions for URLs, views, and forms
- Authentication patterns
- Form validation best practices
- Security guidelines
- UI/UX design principles

Additional documentation:
- `NAMING_CONVENTIONS_ANALYSIS.md` - Detailed naming analysis
- `NAMING_CONVENTIONS_QUICK_REFERENCE.md` - Quick reference guide
- `CHANGE_PASSWORD_FEATURE.md` - Password change feature documentation
- `COPILOT_INSTRUCTIONS_UPDATES.md` - Recent updates summary

## Deployment

### Production Checklist
- [ ] Set `DEBUG = False`
- [ ] Configure proper `ALLOWED_HOSTS`
- [ ] Use PostgreSQL instead of SQLite
- [ ] Set up proper static file serving (WhiteNoise, CDN, or web server)
- [ ] Configure production email backend
- [ ] Set up Celery with proper broker (Redis recommended)
- [ ] Enable HTTPS and secure cookies
- [ ] Configure proper logging and monitoring
- [ ] Set strong `SECRET_KEY`
- [ ] Regular database backups
- [ ] Set up error tracking (Sentry, etc.)

### Recommended Production Stack
- **Web Server**: Gunicorn or uWSGI
- **Reverse Proxy**: Nginx
- **Database**: PostgreSQL
- **Cache**: Redis
- **Task Queue**: Celery with Redis broker
- **Static Files**: WhiteNoise or CDN
- **Hosting**: DigitalOcean, AWS, Heroku, or similar

## Architecture Patterns

### Service Layer
Business logic is separated into service classes:
```python
from accounts.services import GoogleRawLoginFlowService

service = GoogleRawLoginFlowService()
auth_url = service.get_authorization_url()
```

### Email Fallback Pattern
Reliable email sending with automatic fallback:
```python
send_email_with_fallback(
    send_verification_email,      # Celery task
    _send_verification_email_core, # Fallback function
    user_email, verification_url, app_name
)
```

### AJAX Response Pattern
Consistent JSON responses:
```python
if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
    return JsonResponse({
        'success': True,
        'message': 'Operation successful',
        'redirect_url': '/success/'
    })
```

## Contributing

When contributing, ensure you:
1. Follow the naming conventions in `NAMING_CONVENTIONS_QUICK_REFERENCE.md`
2. Update tests for any new features
3. Update documentation in copilot-instructions.md
4. Run tests before submitting PR
5. Follow the code style and patterns already established

## License
[Specify your license]

## Support
For issues, questions, or contributions, please refer to the project documentation or open an issue in the repository.

---

**Built with ❤️ using Django, Tailwind CSS, and Alpine.js**