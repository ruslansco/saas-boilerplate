# Django SaaS Boilerplate - AI Developer Instructions

## 1. Project Overview & Architecture

This is a **Django-based Software as a Service (SaaS) boilerplate** designed to accelerate the development of subscription-based web applications. It provides a production-ready foundation with modern tooling, authentication, and extensible architecture.

### Core Application Structure
- **Configuration**: `conf/` - Django settings, URL routing, WSGI/ASGI configuration, and environment variables
- **Core App**: `core/` - Base models (TimestampAbstract), context processors, shared utilities
- **Accounts App**: `accounts/` - User authentication, authorization, profile management, Google OAuth integration
- **Communications App**: `communications/` - Email service, notifications, and messaging functionality
- **Frontend Stack**: `theme/` - Tailwind CSS with Alpine.js components for modern, responsive UI
- **Templates**: `templates/` - Base templates and reusable components

### Key Data Models
The core data architecture centers around user management, and extensibility:

**User Management:**
- `User` (Custom AbstractUser with UUID primary key and extensive profile fields)
- `UserPreferences` (User-specific settings and notification preferences)
- `IPAddress` (GeoIP tracking with location data)
- `UserActivity` & `UserActivityLog` (Activity and page-level tracking)

**Authentication & Security:**
- `EmailVerificationToken` (Email verification with expiration)
- `PasswordResetToken` (Secure password reset tokens)
- `AuditLog` (Security and compliance audit trail)

**Base Model:**
- All major models inherit from `TimestampAbstract` (provides `created_date`, `updated_date`)
- UUID-based primary keys for security and scalability

**Critical Patterns**:
- All models inherit from `TimestampAbstract` base class
- Custom User model extends Django's AbstractUser with business fields
- Service layer pattern for business logic (e.g., `GoogleRawLoginFlowService`)
- Middleware for activity tracking and user session management
- Role-based access control for team features
- Token-based verification with expiration and one-time use
- Comprehensive audit logging for security and compliance

**See `accounts/MODELS_DOCUMENTATION.md` for detailed model documentation.**

## 2. Development & Deployment Workflows

### Virtual Environment (REQUIRED)
Always activate the virtual environment before running any commands:
```bash
source venv/bin/activate  # On macOS/Linux
# venv\Scripts\activate  # On Windows
```

### Running the Application
```bash
# Start Django development server
python manage.py runserver

# Start Tailwind CSS compilation in watch mode (REQUIRED for UI development)
python manage.py tailwind start

# Start Celery worker for background tasks (email, async operations)
celery -A core worker -l info

# Start Redis server (required for Celery and caching)
redis-server
```

### Database Management
```bash
# Create migrations after model changes
python manage.py makemigrations

# Apply migrations to database
python manage.py migrate

# Create superuser for admin access
python manage.py createsuperuser

# Open Django shell for testing
python manage.py shell
```

### Essential Setup Commands
```bash
# Install Tailwind dependencies (first time setup)
python manage.py tailwind install

# Collect static files for production
python manage.py collectstatic

# Run tests
python manage.py test
```

## 3. Core Architecture Patterns

### Authentication & Authorization
The boilerplate provides a complete authentication system:
- **Custom User Model**: Extends Django's `AbstractUser` with UUID primary keys
- **Google OAuth Integration**: Service-based OAuth flow with `GoogleRawLoginFlowService`
- **Email Verification**: Token-based email verification system
- **Password Reset**: Secure password reset flow with email tokens (for forgotten passwords)
- **Password Change**: Authenticated users can change their password with current password verification
- **Activity Tracking**: Middleware tracks user activity and login sessions

**Key Files**:
- `accounts/models.py` - User model and profile fields
- `accounts/views.py` - Authentication views (signup, signin, password reset, password change)
- `accounts/forms.py` - Form validation (SignInForm, SignUpForm, ChangePasswordForm, SetPasswordForm)
- `accounts/services.py` - Google OAuth service layer
- `accounts/middleware.py` - Activity tracking and session management

**Authentication Features**:
- **Password Reset** (`password_reset_confirm`): For users who forgot their password (token-based, no login required)
- **Password Change** (`change_password`): For logged-in users who know their current password
- Both send email notifications and use `update_session_auth_hash` to maintain session

### Service Layer Pattern
Business logic is separated into service classes for maintainability:
```python
# Example: Google OAuth service
from accounts.services import GoogleRawLoginFlowService

service = GoogleRawLoginFlowService()
auth_url = service.get_authorization_url()
```

### Email System with Celery
Asynchronous email sending with automatic fallback:
- **Celery Tasks**: `communications/tasks.py` contains email tasks
- **Fallback Pattern**: If Celery unavailable, falls back to synchronous sending
- **Email Types**: Verification, password reset, password change, welcome, login alerts

```python
# Pattern used throughout the codebase
send_email_with_fallback(
    send_verification_email,
    _send_verification_email_core,
    user_email, verification_url, app_name
)
```

## 4. Frontend Architecture & UI Standards

### Technology Stack
- **Tailwind CSS**: Utility-first CSS framework with custom configuration
- **Alpine.js**: Lightweight JavaScript framework for reactive components
- **django-tailwind**: Django integration for Tailwind CSS compilation
- **django-browser-reload**: Auto-reload during development

### Tailwind Development Workflow
```bash
# ALWAYS run this during UI development
python manage.py tailwind start
```

This watches for changes and compiles Tailwind CSS in real-time.

### Template Structure
```
templates/
  ├── base.html              # Base template with common structure
  ├── components/            # Reusable UI components
  └── emails/               # Email templates
accounts/templates/
  ├── signin.html
  ├── signup.html
  ├── recover.html
  ├── set_password.html
  ├── change_password.html
  └── profile.html
      └── profile_tabs/      # Profile page tabs (profile, activity, security)
theme/
  ├── static/               # Compiled CSS/JS
  └── static_src/           # Source files for Tailwind
      └── src/
          └── styles.css    # Tailwind directives
```

### Context Processors
Global template variables available in all templates:
- `APP_NAME` - Application name from settings
- `APP_DOMAIN` - Application domain
- `APP_TITLE` - Application title
- `APP_VERSION` - Application version
- `is_localhost` - Development environment detection
- `captcha_required` - Smart CAPTCHA display logic
- `google_captcha_site_key` - Google reCAPTCHA key

**Location**: `core/context_processors.py`

### AJAX Response Pattern
Standard JSON response format used throughout:
```python
def handle_ajax_response(request, success=True, message='', 
                        redirect_url='', errors=None, status=200):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': success,
            'message': message,
            'redirect_url': redirect_url,
            'errors': errors
        })
```

## 5. Key Development Practices

### Adding New Apps
When adding a new Django app to extend functionality:
1. Create the app: `python manage.py startapp <app_name>`
2. Add to `INSTALLED_APPS` in `conf/settings.py`
3. Create models inheriting from `TimestampAbstract`
4. Add URL patterns to `conf/urls.py`
5. Create migrations: `python manage.py makemigrations <app_name>`
6. Apply migrations: `python manage.py migrate`

### Working with Models
All models should follow these patterns:
```python
from core.models import TimestampAbstract
import uuid

class YourModel(TimestampAbstract):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    # ... other fields
    
    class Meta:
        ordering = ['-created_date']
```

### Form Validation Patterns
Forms should include comprehensive validation:
```python
from django import forms
from .models import YourModel

class YourModelForm(forms.ModelForm):
    class Meta:
        model = YourModel
        fields = ['field1', 'field2']
    
    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.owner:
            instance.owner = self.owner
        if commit:
            instance.save()
        return instance
```

### View Patterns
Standard view structure with AJAX support:
```python
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

@login_required
def your_view(request):
    if request.method == 'POST':
        # Handle AJAX requests
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            # Process data
            return JsonResponse({
                'success': True,
                'message': 'Success message'
            })
    
    # Regular GET request
    context = {'data': 'value'}
    return render(request, 'your_template.html', context)
```

### Security Best Practices
- **User-scoped queries**: Always filter by `request.user`:
  ```python
  items = YourModel.objects.filter(owner=request.user)
  ```
- **UUID URLs**: Use UUIDs instead of sequential IDs to prevent enumeration
- **CSRF protection**: Ensure CSRF tokens in all forms
- **Login required**: Use `@login_required` decorator for protected views
- **Input validation**: Validate all user input in forms and views

### Logging Best Practices
The project uses a comprehensive logging system with separate log files for each app:

**Available Loggers**:
- `django` - Core Django framework logs
- `accounts` - Authentication and user management
- `communications` - Email and messaging
- `core` - Core application logic
- `celery` - Background tasks

**Usage Pattern**:
```python
import logging
logger = logging.getLogger('accounts')  # Use your app name

# In your views/functions
logger.debug(f"User {user.username} started authentication")
logger.info(f"User {user.email} logged in successfully")
logger.warning(f"Multiple login attempts from IP: {ip}")
logger.error(f"Failed to process request: {str(error)}")
```

**Log Files**: All logs are stored in `logs/` directory with automatic rotation (10MB max, 5 backups):
- `django.log` - Django framework logs
- `accounts.log` - Account-specific logs
- `communications.log` - Email/messaging logs
- `core.log` - Core application logs
- `celery.log` - Background task logs
- `errors.log` - All ERROR/CRITICAL logs from all apps

**Testing**: Run `python test_logging.py` to verify logging configuration.

### Naming Conventions & Standards

This project follows consistent naming conventions based on Django and industry best practices:

**URL Patterns** (`urls.py`):
- Use descriptive, action-based names: `signup`, `signin`, `signout`, `change_password`
- User profile URLs: `view_profile`, `profile_update`, `profile_image_update`
- Password management: `password_reset_request`, `password_reset_confirm`, `change_password`
- Email actions: `verify_email`, `resend_verification`
- Avoid redundant prefixes like "user_" when context is clear
- Use underscores for multi-word names (snake_case)

**View Functions** (`views.py`):
- Match URL pattern names for consistency: `auth_signup()`, `auth_signin()`, `change_password()`
- Profile management: `view_profile()`, `profile_update()`, `profile_image_update()`
- Password operations: `password_reset_request()`, `password_reset_confirm()`, `change_password()`
- Use descriptive action verbs: `verify`, `update`, `delete`, `resend`
- Avoid redundant "user_" prefix when operating in user context

**Form Classes** (`forms.py`):
- Descriptive, model-based names: `SignInForm`, `SignUpForm`, `ChangePasswordForm`
- Password forms: `SetPasswordForm` (token-based reset), `ChangePasswordForm` (authenticated change)
- Profile forms: `ProfileUpdateForm`, `UserSocialMediaForm`
- Verification forms: `EmailVerificationForm`, `PasswordResetRequestForm`
- Use standard Django form suffixes: `Form`, `ModelForm`

**Key Distinctions**:
- **Password Reset** vs **Password Change**:
  - `password_reset_confirm()` + `SetPasswordForm`: For forgotten passwords (token-based, no login)
  - `change_password()` + `ChangePasswordForm`: For logged-in users (requires current password)
- **Profile Updates**: Use `profile_update()` not `update_user_profile()` (context is clear)
- **Image Operations**: Use `profile_image_update()`, `profile_image_delete()` (clear actions)

**Why These Conventions**:
- **Clarity**: Names clearly indicate purpose without redundancy
- **Consistency**: Similar operations follow similar patterns
- **Django Standards**: Aligns with Django's built-in naming (e.g., `PasswordChangeForm`)
- **Scalability**: Easy to extend without confusion
- **Developer Experience**: Quick understanding for new developers

**Reference**: See `NAMING_CONVENTIONS_ANALYSIS.md` for detailed analysis and migration guide.

## 6. Integration Points & Services

### External Services
- **Google OAuth**: Authentication via Google accounts
- **GeoIP2**: Location detection for analytics and security
- **Celery + Redis**: Background task processing
- **Email Service**: SMTP-based email delivery

### Background Tasks (Celery)
Located in `communications/tasks.py` and `accounts/tasks.py`:
- Email sending (verification, password reset, password change, welcome, alerts)
- Location detection via GeoIP2
- Long-running async operations

**Task Pattern**:
```python
from celery import shared_task

@shared_task
def your_task(param1, param2):
    # Task logic
    return result
```

### Email Service Architecture
The boilerplate uses a fallback pattern for reliability:
1. **Primary**: Celery async task for email sending
2. **Fallback**: Synchronous email sending if Celery unavailable
3. **Templates**: HTML email templates in `templates/emails/`

### Static Files & Media
- **Static files**: CSS, JS, images in `theme/static/`
- **Media files**: User uploads (configure `MEDIA_ROOT` and `MEDIA_URL`)
- **Tailwind compilation**: Source in `theme/static_src/`, output in `theme/static/`

### Environment Variables
Key variables in `.env`:
```env
# Core Settings
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
ENVIRONMENT=development

# App Configuration
APP_NAME=Your App Name
APP_DOMAIN=yourdomain.com
APP_TITLE=Your App - SaaS Platform
APP_VERSION=1.0.0

# Database
DB_ENGINE=django.db.backends.postgresql
DB_NAME=your_db_name
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_HOST=localhost
DB_PORT=5432

# Email Configuration
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@example.com
EMAIL_HOST_PASSWORD=your-app-password

# Google OAuth
GOOGLE_OAUTH_CLIENT_ID=your-client-id
GOOGLE_OAUTH_CLIENT_SECRET=your-client-secret

# Celery & Redis
CELERY_BROKER_URL=redis://localhost:6379/0

# Security
GOOGLE_RECAPTCHA_SITE_KEY=your-site-key
GOOGLE_RECAPTCHA_SECRET_KEY=your-secret-key
```

## 7. Frontend Stack & UI/UX Standards

### Technology Stack
- **Tailwind CSS**: Utility-first styling with custom design system (requires compilation via django-tailwind package)
- **Alpine.js**: Lightweight reactive components for dynamic interactions
- **JSON APIs**: Most forms communicate via JSON endpoints
- **Design System**: Build sophisticated UI/UX according to established industry standards and app conventions

**UI/UX Design Principles**:
- **Professional Design System**: Use the established slate color palette for modern, professional appearance
  - Light mode: `bg-slate-50/90`, `border-slate-200/50`, `text-slate-700`
  - Dark mode: `bg-slate-800/70`, `border-slate-700/20`, `text-slate-300`
  - Gradients: `from-slate-700 via-slate-600 to-slate-700` for headers and banners
  - Card backgrounds: `bg-slate-50/90 dark:bg-slate-800/70` with subtle transparency
- **Responsive Design**: Mobile-first approach with sophisticated breakpoint management
- **Dark Mode Support**: Full dark/light theme system with `$store.app.theme` state management
- **Smooth Animations**: Use transition classes (`transition-all duration-300`) and sophisticated hover effects
- **Component Consistency**: Follow established component patterns (`.panel`, `.btn`, `.form-input` classes)
- **Accessibility**: Implement proper ARIA labels, focus states, and keyboard navigation
- **Visual Hierarchy**: Use subtle gradients and proper spacing for content hierarchy
- **Modern Interactions**: Implement micro-animations, hover transforms (`group-hover:scale-110 transition-transform`)

**Key UI Patterns**:
- Sidebar with collapsible/hover states (`.collapsible-vertical` layouts)
- Theme customizer with real-time preview capabilities
- Notification dropdowns with filtering and status management
- Multi-step forms with progress indicators and smooth transitions
- Dashboard cards with shadow effects and proper spacing (`.panel` class)
- Gradient buttons and sophisticated form styling

## 8. Security & Permissions Patterns

### Authentication Flow
- Custom User model with group-based permissions
- Token-based password reset flows
- Activity tracking middleware
- Impersonation support for admin users

### Data Protection
- User-scoped queries throughout (e.g., `Project.objects.filter(owner=request.user)`)
- UUID-based URLs prevent enumeration
- Comprehensive input validation in forms

### Security Middleware
- `UpdateLastActivityMiddleware`: Tracks user activity timestamps
- `UserActivityLogMiddleware`: Logs user actions for audit trails
- CSRF protection on all forms
- Rate limiting on authentication endpoints

### Best Practices
- Always use `@login_required` decorator for protected views
- Validate and sanitize all user input
- Use Django's built-in password validation
- Implement proper session management
- Regular security updates for dependencies

## 9. Testing & Debugging

### Development Tools
- Django Debug Toolbar (optional, add to requirements if needed)
- Browser reload for live development
- Django shell for interactive testing
- Admin interface for data management

### Logging System
The project uses a comprehensive logging system with separate log files for each app:
- All logs stored in `logs/` directory with automatic rotation (10MB per file)
- Separate loggers for: `django`, `accounts`, `communications`, `core`, `celery`
- Centralized error logging in `errors.log`
- Run `python test_logging.py` to verify configuration

**Viewing Logs**:
```bash
# Watch logs in real-time
tail -f logs/accounts.log
tail -f logs/errors.log

# Search for specific events
grep "ERROR" logs/*.log
grep "user@example.com" logs/accounts.log
```

### Testing Commands
```bash
# Run all tests
python manage.py test

# Run specific app tests
python manage.py test accounts

# Test logging configuration
python test_logging.py

# Run with coverage
coverage run manage.py test
coverage report
```

## 10. Deployment Considerations

### Production Checklist
- Set `DEBUG = False`
- Configure proper `ALLOWED_HOSTS`
- Use PostgreSQL instead of SQLite
- Set up proper static file serving (WhiteNoise, CDN, or web server)
- Configure email backend (SMTP, SendGrid, etc.)
- Set up Celery with proper broker (Redis recommended)
- Enable HTTPS and secure cookies
- Configure proper logging
- Set strong `SECRET_KEY`
- Regular database backups

### Recommended Production Stack
- **Web Server**: Gunicorn or uWSGI
- **Reverse Proxy**: Nginx
- **Database**: PostgreSQL
- **Cache**: Redis
- **Task Queue**: Celery with Redis broker
- **Static Files**: WhiteNoise or CDN
- **Hosting**: DigitalOcean, AWS, Heroku, or similar

This boilerplate emphasizes **clean code**, **extensibility**, and **production-ready patterns**. Always consider security, scalability, and maintainability when adding new features.

## Key Files to Check Before Changes
- `accounts/models.py` - User model and authentication
- `accounts/views.py` - Authentication views and logic
- `accounts/forms.py` - Form validation and processing
- `communications/tasks.py` - Email and background tasks
- `core/context_processors.py` - Global template variables
- `conf/settings.py` - Application configuration
- `conf/urls.py` - URL routing
