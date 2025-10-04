from __future__ import absolute_import, unicode_literals
import os
from celery import Celery
from django.conf import settings

# Set default Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'conf.settings')

app = Celery('saas-boilerplate')

# Use string format for broker connection
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load task modules from all registered Django apps.
app.autodiscover_tasks()

""" 
@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
"""