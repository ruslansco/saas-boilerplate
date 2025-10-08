from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django.conf import settings
from accounts.services import GoogleRawLoginFlowService


class Command(BaseCommand):
    help = 'Test Google OAuth configuration and generate test URLs'

    def add_arguments(self, parser):
        parser.add_argument(
            '--host',
            type=str,
            default='localhost:8000',
            help='Host to test with (default: localhost:8000)'
        )
        parser.add_argument(
            '--https',
            action='store_true',
            help='Use HTTPS instead of HTTP'
        )

    def handle(self, *args, **options):
        host = options['host']
        use_https = options['https']
        
        self.stdout.write(self.style.HTTP_INFO('=== Google OAuth Configuration Test ==='))
        
        # Check settings
        self.stdout.write('\n1. Checking Environment Variables:')
        client_id = getattr(settings, 'GOOGLE_OAUTH2_CLIENT_ID', None)
        client_secret = getattr(settings, 'GOOGLE_OAUTH2_SECRET_ID', None)
        project_id = getattr(settings, 'GOOGLE_OAUTH2_PROJECT_ID', None)
        base_url = getattr(settings, 'BASE_BACKEND_URL', None)

        self.stdout.write(f'   GOOGLE_OAUTH2_CLIENT_ID: {"✓ Set" if client_id else "✗ Missing"}')
        self.stdout.write(f'   GOOGLE_OAUTH2_SECRET_ID: {"✓ Set" if client_secret else "✗ Missing"}')
        self.stdout.write(f'   GOOGLE_OAUTH2_PROJECT_ID: {"✓ Set" if project_id else "✗ Missing"}')
        self.stdout.write(f'   BASE_BACKEND_URL: {base_url or "✗ Missing"}')

        if not all([client_id, client_secret, project_id]):
            self.stdout.write(self.style.ERROR('\n❌ Missing required Google OAuth credentials!'))
            self.stdout.write('Please set GOOGLE_OAUTH2_CLIENT_ID, GOOGLE_OAUTH2_SECRET_ID, and GOOGLE_OAUTH2_PROJECT_ID in your environment.')
            return
        
        # Test URL generation
        self.stdout.write('\n2. Testing URL Generation:')
        
        # Create a mock request
        factory = RequestFactory()
        protocol = 'https' if use_https else 'http'
        test_url = f'{protocol}://{host}/test/'
        request = factory.get(test_url, HTTP_HOST=host)
        
        try:
            service = GoogleRawLoginFlowService()
            
            # Test production URL (without request)
            production_redirect = service._get_redirect_uri()
            self.stdout.write(f'   Production Redirect URI: {production_redirect}')
            
            # Test development URL (with request)
            dev_redirect = service._get_redirect_uri(request)
            self.stdout.write(f'   Development Redirect URI: {dev_redirect}')
            
            # Generate authorization URL
            auth_url, state = service.get_authorization_url(request)
            self.stdout.write(f'   Generated State: {state[:20]}...')
            
            self.stdout.write(f'\n3. Google Authorization URL:')
            self.stdout.write(f'   {auth_url}')
            
            self.stdout.write(f'\n4. Local Test URLs:')
            self.stdout.write(f'   Sign In: {protocol}://{host}/auth/signin/')
            self.stdout.write(f'   Google Redirect: {protocol}://{host}/oauth/redirect/')
            self.stdout.write(f'   OAuth Callback: {protocol}://{host}/oauth/callback/')
            
            self.stdout.write(self.style.SUCCESS('\n✅ Google OAuth configuration looks good!'))
            
            self.stdout.write(f'\n5. Setup Instructions:')
            self.stdout.write('   • Make sure your Google OAuth app has the following redirect URIs:')
            self.stdout.write(f'     - {production_redirect} (for production)')
            self.stdout.write(f'     - {dev_redirect} (for development)')
            self.stdout.write('   • Ensure your Google OAuth app is configured for web application')
            self.stdout.write('   • Verify your client ID and secret are correct')
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'\n❌ Error testing Google OAuth: {e}'))
            import traceback
            self.stdout.write(traceback.format_exc())