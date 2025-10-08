"""
Management command to update Django Site model with current settings
"""
from django.core.management.base import BaseCommand
from django.contrib.sites.models import Site
from django.conf import settings


class Command(BaseCommand):
    help = 'Updates Django Site model with APP_DOMAIN and APP_NAME from settings'

    def handle(self, *args, **options):
        try:
            # Get or create the default site
            site, created = Site.objects.get_or_create(
                id=settings.SITE_ID,
                defaults={
                    'domain': settings.APP_DOMAIN,
                    'name': settings.APP_NAME
                }
            )
            
            if not created:
                # Update existing site
                site.domain = settings.APP_DOMAIN
                site.name = settings.APP_NAME
                site.save()
                
            self.stdout.write(
                self.style.SUCCESS(
                    f'✅ Successfully updated Site:\n'
                    f'   Domain: {site.domain}\n'
                    f'   Name: {site.name}'
                )
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ Error updating Site: {str(e)}')
            )
