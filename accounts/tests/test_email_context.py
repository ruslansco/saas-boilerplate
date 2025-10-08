#!/usr/bin/env python
"""
Test script to verify email context processor variables are working.

Usage:
    python test_email_context.py
"""

import os
import sys
import django

# Setup Django environment
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'conf.settings')
django.setup()

from django.template.loader import render_to_string
from django.conf import settings
from communications.tasks import get_email_context
from datetime import datetime


def test_get_email_context():
    """Test that get_email_context() returns correct variables."""
    print("\n" + "="*60)
    print("TEST 1: get_email_context() function")
    print("="*60)
    
    context = get_email_context()
    
    print("\nContext variables returned:")
    for key, value in context.items():
        print(f"  {key}: {value}")
    
    # Verify all required keys exist
    required_keys = ['APP_NAME', 'APP_DOMAIN', 'APP_TITLE', 'APP_VERSION']
    missing_keys = [key for key in required_keys if key not in context]
    
    if missing_keys:
        print(f"\n❌ FAILED: Missing keys: {missing_keys}")
        return False
    else:
        print("\n✅ PASSED: All required keys present")
        return True


def test_email_template_rendering():
    """Test that email templates render with context variables."""
    print("\n" + "="*60)
    print("TEST 2: Email template rendering")
    print("="*60)
    
    # Create test context
    context = {
        'user': {
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'test@example.com',
            'date_joined': datetime.now(),
        },
        'login_url': 'http://localhost:8000/accounts/signin/',
        'help_url': 'http://localhost:8000/help/',
    }
    # Add context processor variables
    context.update(get_email_context())
    
    print("\nAttempting to render welcome.html template...")
    
    try:
        # Try to render the welcome email template
        html_content = render_to_string('emails/welcome.html', context)
        
        # Check if APP_NAME appears in rendered content
        app_name = settings.APP_NAME
        if app_name in html_content:
            print(f"✅ PASSED: APP_NAME ('{app_name}') found in rendered template")
            
            # Count occurrences
            count = html_content.count(app_name)
            print(f"   Found {count} occurrence(s) of APP_NAME")
            return True
        else:
            print(f"❌ FAILED: APP_NAME ('{app_name}') NOT found in rendered template")
            print("\nFirst 500 characters of rendered content:")
            print(html_content[:500])
            return False
            
    except Exception as e:
        print(f"❌ FAILED: Error rendering template: {str(e)}")
        return False


def test_all_required_variables():
    """Test that all context variables are available in settings."""
    print("\n" + "="*60)
    print("TEST 3: Settings configuration")
    print("="*60)
    
    required_settings = {
        'APP_NAME': 'Application name',
        'APP_DOMAIN': 'Application domain',
        'APP_TITLE': 'Application title',
        'APP_VERSION': 'Application version',
    }
    
    all_present = True
    
    for setting, description in required_settings.items():
        if hasattr(settings, setting):
            value = getattr(settings, setting)
            print(f"✅ {setting}: {value}")
        else:
            print(f"❌ {setting}: NOT SET ({description})")
            all_present = False
    
    if all_present:
        print("\n✅ PASSED: All settings configured")
        return True
    else:
        print("\n❌ FAILED: Some settings missing")
        return False


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("EMAIL CONTEXT PROCESSOR TEST SUITE")
    print("="*60)
    
    results = []
    
    # Run tests
    results.append(("Settings Check", test_all_required_variables()))
    results.append(("Context Function", test_get_email_context()))
    results.append(("Template Rendering", test_email_template_rendering()))
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed! Email context variables are working correctly.")
        return 0
    else:
        print("\n⚠️  Some tests failed. Please check the output above.")
        return 1


if __name__ == '__main__':
    sys.exit(main())
