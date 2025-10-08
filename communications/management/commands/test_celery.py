from django.core.management.base import BaseCommand
from communications.tasks import test_celery_connection
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Test Celery connection and task execution'

    def handle(self, *args, **options):
        try:
            self.stdout.write("Testing Celery connection...")
            
            # Try to send a test task
            result = test_celery_connection.delay()
            self.stdout.write(f"Task queued with ID: {result.id}")
            
            # Try to get the result (this will block until task completes)
            try:
                task_result = result.get(timeout=10)  # Wait up to 10 seconds
                self.stdout.write(self.style.SUCCESS(f"✓ Task completed successfully: {task_result}"))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"⚠ Task queued but couldn't get result: {e}"))
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"✗ Celery connection failed: {e}"))
            
            # Test broker connection
            try:
                from celery import current_app
                broker_connection = current_app.broker_connection()
                broker_connection.connect()
                broker_connection.release()
                self.stdout.write(self.style.SUCCESS("✓ Broker connection test successful"))
            except Exception as broker_error:
                self.stdout.write(self.style.ERROR(f"✗ Broker connection failed: {broker_error}"))