# Logs Directory

This directory contains application log files with automatic rotation.

## Log Files

- **django.log** - Core Django framework logs (requests, middleware, etc.)
- **accounts.log** - User authentication, profile, and account-related logs
- **communications.log** - Email sending, notifications, and messaging logs
- **core.log** - Core application logic and utilities
- **celery.log** - Background task processing logs
- **errors.log** - All ERROR and CRITICAL level logs from all applications

## Log Rotation

All log files use `RotatingFileHandler` with the following configuration:
- Maximum file size: 10MB
- Backup count: 5 files (10 for errors.log)
- Total storage per log: ~50MB (100MB for errors.log)

When a log file reaches 10MB, it's automatically rotated:
- `django.log` → `django.log.1` → `django.log.2` → ... → `django.log.5`

## Log Levels

Logs are configured with the following levels:

### Development (DEBUG=True)
- **Console**: All DEBUG and above messages
- **Files**: DEBUG and above for app logs, INFO for Django

### Production (DEBUG=False)
- **Console**: INFO and above messages only
- **Files**: INFO and above for all logs

## Using Logging in Your Code

### Import Logger
```python
import logging

# Get logger for your app
logger = logging.getLogger('accounts')  # or 'communications', 'core', etc.
```

### Log Messages
```python
# Debug information (development only)
logger.debug(f"User {user.username} authentication started")

# General information
logger.info(f"User {user.email} logged in successfully")

# Warning messages
logger.warning(f"Multiple failed login attempts from IP: {ip_address}")

# Error messages (also logged to errors.log)
logger.error(f"Failed to send email to {email}: {str(error)}")

# Critical errors (also logged to errors.log)
logger.critical(f"Database connection failed: {str(error)}")
```

### Example Usage

#### In views.py
```python
import logging
logger = logging.getLogger('accounts')

def signin_view(request):
    logger.info(f"Sign-in attempt from IP: {get_client_ip(request)}")
    
    if form.is_valid():
        user = authenticate(...)
        if user:
            login(request, user)
            logger.info(f"User {user.email} authenticated successfully")
        else:
            logger.warning(f"Failed authentication for {email}")
    else:
        logger.error(f"Invalid form submission: {form.errors}")
```

#### In tasks.py (Celery)
```python
import logging
logger = logging.getLogger('celery')

@shared_task
def send_email_task(to_email):
    logger.info(f"Starting email task for {to_email}")
    try:
        # Send email logic
        logger.info(f"Email sent successfully to {to_email}")
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {str(e)}")
        raise
```

## Testing Logs

Run the test script to verify logging is working:
```bash
python test_logging.py
```

This will create test entries in all log files.

## Viewing Logs

### Tail logs in real-time
```bash
# Watch all Django logs
tail -f logs/django.log

# Watch all errors
tail -f logs/errors.log

# Watch multiple logs
tail -f logs/*.log
```

### Search logs
```bash
# Find all ERROR messages
grep ERROR logs/*.log

# Find specific user activity
grep "user@example.com" logs/accounts.log

# Find recent errors (last 50 lines)
tail -50 logs/errors.log
```

## Maintenance

### Clear old logs manually
```bash
# Remove all log files (they'll be recreated automatically)
rm logs/*.log*

# Keep the structure
rm logs/*.log.* && > logs/django.log
```

### Monitor disk usage
```bash
# Check log directory size
du -sh logs/

# List all log files with sizes
ls -lh logs/
```

## Production Considerations

For production environments, consider:
1. Using a centralized logging service (e.g., Sentry, Loggly, Papertrail)
2. Increasing `maxBytes` and `backupCount` for higher traffic
3. Setting up log monitoring and alerting
4. Regular log analysis for security and performance insights
