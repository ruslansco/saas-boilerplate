#!/usr/bin/env python
"""
Test script for profile picture functionality
Run with: python test_profile_picture.py
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'conf.settings')
django.setup()

from accounts.models import User
from django.conf import settings

def test_profile_picture_logic():
    print("=" * 60)
    print("PROFILE PICTURE LOGIC TEST")
    print("=" * 60)
    
    # Test settings
    print("\n1. Media Configuration:")
    print(f"   MEDIA_ROOT: {settings.MEDIA_ROOT}")
    print(f"   MEDIA_URL: {settings.MEDIA_URL}")
    print(f"   Media directory exists: {os.path.exists(settings.MEDIA_ROOT)}")
    
    # Get first user for testing
    try:
        user = User.objects.first()
        if not user:
            print("\n❌ No users found in database. Create a user first.")
            return
        
        print(f"\n2. Testing with user: {user.email}")
        print(f"   Profile picture field value: {user.profile_picture.name if user.profile_picture else 'None'}")
        
        # Test get_profile_picture_url method
        profile_url = user.get_profile_picture_url()
        print(f"\n3. get_profile_picture_url() result:")
        print(f"   URL: {profile_url}")
        print(f"   Type: {type(profile_url)}")
        
        # Test get_profile_picture_display method
        profile_info = user.get_profile_picture_display()
        print(f"\n4. get_profile_picture_display() result:")
        for key, value in profile_info.items():
            print(f"   {key}: {value}")
        
        # Check if profile picture file exists
        if user.profile_picture:
            picture_path = os.path.join(settings.MEDIA_ROOT, user.profile_picture.name)
            print(f"\n5. File System Check:")
            print(f"   Full path: {picture_path}")
            print(f"   File exists: {os.path.exists(picture_path)}")
            
            if os.path.exists(picture_path):
                file_size = os.path.getsize(picture_path)
                print(f"   File size: {file_size} bytes")
        
        # Test initials
        print(f"\n6. User Initials:")
        print(f"   Display name: {user.display_name}")
        print(f"   Initials: {user.initials}")
        
        print("\n" + "=" * 60)
        print("✅ Test completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Error during test: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    test_profile_picture_logic()
