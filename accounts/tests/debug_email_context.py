#!/usr/bin/env python
"""
Debug script to test email context variables.
"""
import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'conf.settings')
django.setup()

from django.conf import settings
from django.template.loader import render_to_string
from communications.tasks import get_email_context

print("="*60)
print("EMAIL CONTEXT DEBUG")
print("="*60)

# Check settings
print("\n1. Settings values:")
print(f"   APP_NAME: {settings.APP_NAME}")
print(f"   APP_DOMAIN: {settings.APP_DOMAIN}")
print(f"   APP_TITLE: {settings.APP_TITLE}")
print(f"   APP_VERSION: {settings.APP_VERSION}")

# Check get_email_context()
print("\n2. get_email_context() returns:")
email_context = get_email_context()
for key, value in email_context.items():
    print(f"   {key}: {value}")

# Try rendering a simple template
print("\n3. Testing template rendering...")
context = {
    'user': {
        'first_name': 'Test',
        'email': 'test@example.com',
    },
    'login_url': 'http://localhost:8000/accounts/signin/',
    'help_url': 'http://localhost:8000/help/',
}
# Add email context
context.update(get_email_context())

print("\n4. Full context being passed to template:")
for key, value in context.items():
    print(f"   {key}: {value}")

try:
    html = render_to_string('emails/welcome.html', context)
    
    print("\n5. Checking rendered HTML for APP_NAME...")
    if settings.APP_NAME in html:
        print(f"   ✅ Found '{settings.APP_NAME}' in rendered HTML")
        count = html.count(settings.APP_NAME)
        print(f"   Found {count} occurrences")
    else:
        print(f"   ❌ '{settings.APP_NAME}' NOT FOUND in rendered HTML")
        print("\n   First 500 characters of rendered HTML:")
        print(html[:500])
        
        # Check if {{ APP_NAME }} appears literally (not rendered)
        if "{{ APP_NAME }}" in html:
            print("\n   ⚠️  PROBLEM: '{{ APP_NAME }}' appears literally (variable not rendered!)")
            print("   This means the context is not being passed correctly.")
        
except Exception as e:
    print(f"   ❌ Error rendering template: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*60)
