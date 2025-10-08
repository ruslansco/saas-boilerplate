from django.utils import timezone
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth.signals import user_logged_out
from django.core.cache import cache
import logging

from .models import User, UserActivityLog, IPAddress
from .tasks import detect_location_by_ip, _detect_location_by_ip_core  # Import the location detection utility
logger = logging.getLogger(__name__)

class UpdateLastActivityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.user.is_authenticated:
            try:
                last_activity = request.user.last_activity
                if not last_activity or (timezone.now() - last_activity).total_seconds() > 300:  # 5 minutes
                    request.user.update_activity()
            except Exception as e:
                # Log the error (e.g., using Django's logging) instead of crashing
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"Failed to update last activity for user {request.user.id}: {str(e)}")
        return response

class UserActivityLogMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        event_type = view_kwargs.get('event_type', 'page_view')  # Default to page_view

        # Skip logging for static/media files or non-authenticated users
        if not request.user.is_authenticated or request.path.startswith(('/static/', '/media/')):
            return None

        # Optionally skip frequent AJAX requests or specific paths via settings
        if getattr(settings, 'SKIP_ACTIVITY_LOG_PATHS', []) and any(request.path.startswith(p) for p in settings.SKIP_ACTIVITY_LOG_PATHS):
            return None

        cache_key = f"activity_log_{request.user.id}_{request.META.get('REMOTE_ADDR')}"
        if cache.get(cache_key):
            return None  # Skip if logged recently
        cache.set(cache_key, True, 60)  # Limit to once per minute
        
        user = request.user
        path = request.path
        method = request.method
        session_id = request.session.session_key
        ip_address = request.META.get('REMOTE_ADDR')
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        referrer = request.META.get('HTTP_REFERER', '')
        query_params = request.META.get('QUERY_STRING', '')

        try:
            # Check for existing IPAddress record to avoid duplicates
            ip_info = IPAddress.objects.filter(user=user, ip_address=ip_address).order_by('-created_date').first()
            if not ip_info:
                location = {}
                
                # Try to use Celery for asynchronous IP detection
                try:
                    result = detect_location_by_ip.delay(ip_address)
                    location = result.get(timeout=2) if result.ready() else {}
                except Exception as celery_error:
                    # Fallback: Try synchronous location detection if Celery fails
                    logger.warning(f"Celery unavailable for IP detection in middleware: {str(celery_error)}")
                    try:
                        # Call the core function directly (synchronously)
                        location = _detect_location_by_ip_core(ip_address) or {}
                    except Exception as sync_error:
                        logger.warning(f"Synchronous IP detection also failed in middleware: {str(sync_error)}")
                        location = {}
                ip_info = IPAddress.objects.create(
                    user=user,
                    ip_address=ip_address,
                    continent=location.get('continent'),
                    country=location.get('country'),
                    country_short=location.get('country_short'),
                    state=location.get('state'),
                    state_short=location.get('state_short'),
                    city=location.get('city'),
                    zipcode=location.get('zipcode'),
                    network=location.get('network'),
                    latitude=location.get('latitude'),
                    longitude=location.get('longitude'),
                )

            # Get the previous activity log to calculate time spent
            previous_activity = UserActivityLog.objects.filter(user=user, session_id=session_id).order_by('-created_date').first()

            # Create the activity log
            activity = UserActivityLog(
                user=user,
                session_id=session_id,
                path=path,
                method=method,
                ip_address=ip_address,
                ip_info=ip_info,
                user_agent=user_agent,
                referrer=referrer,
                query_params=query_params,
                event_type=event_type,
                next_page_time=timezone.now(),  # Will be updated on the next request
            )

            # Calculate time spent if there's a previous activity
            if previous_activity and previous_activity.next_page_time:
                activity.time_spent = timezone.now() - previous_activity.next_page_time
                previous_activity.next_page_time = timezone.now()
                previous_activity.save(update_fields=['next_page_time'])

            activity.save()
            request.user_activity = activity

        except Exception as e:
            logger.error(f"Error in UserActivityLogMiddleware.process_view: {str(e)}")

        return None

    def process_response(self, request, response):
           # Update the status code of the UserActivityLog record after the response has been processed
        if hasattr(request, 'user_activity'):
            try:
                request.user_activity.status_code = response.status_code
                request.user_activity.save(update_fields=['status_code'])
            except Exception as e:
                logger.error(f"Error in UserActivityLogMiddleware.process_response: {str(e)}")
        return response

    def finalize_activity_log(sender, user, request, **kwargs):
        last_activity = UserActivityLog.objects.filter(user=user, session_id=request.session.session_key).order_by('-created_date').first()
        if last_activity and not last_activity.time_spent:
            last_activity.time_spent = timezone.now() - last_activity.created_date
            last_activity.save(update_fields=['time_spent'])

    user_logged_out.connect(finalize_activity_log)