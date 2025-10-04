"""
Management command to initialize default email templates
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from ...models import EmailTemplate


class Command(BaseCommand):
    help = 'Initialize default email templates for the DevDMV application'

    def handle(self, *args, **options):
        """Create default email templates"""
        templates = [
            {
                'name': 'Welcome Email',
                'email_type': 'welcome',
                'subject_template': 'Welcome to DevDMV, {{ user.first_name|default:user.username }}!',
                'html_template': '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Welcome to DevDMV</title>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; margin: 0; padding: 0; background-color: #f4f4f4; }
        .container { max-width: 600px; margin: 0 auto; background-color: #ffffff; padding: 20px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        .header { text-align: center; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; margin: -20px -20px 20px -20px; }
        .content { padding: 20px 0; }
        .footer { text-align: center; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 14px; }
        .button { display: inline-block; background: #667eea; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; margin: 20px 0; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🏥 Welcome to DevDMV!</h1>
        </div>
        <div class="content">
            <h2>Hello {{ user.first_name|default:user.username }}!</h2>
            <p>Welcome to DevDMV! We're excited to have you join our community of developers and creators.</p>
            <p>Your account has been successfully created. You can now:</p>
            <ul>
                <li>Create and manage projects</li>
                <li>Access our comprehensive development tools</li>
                <li>Connect with other developers</li>
                <li>Track your progress and achievements</li>
            </ul>
            <div style="text-align: center;">
                <a href="{{ login_url }}" class="button">Get Started</a>
            </div>
            <p>If you have any questions or need assistance, don't hesitate to reach out to our support team.</p>
        </div>
        <div class="footer">
            <p>Best regards,<br>The DevDMV Team</p>
            <p><a href="{{ site_url }}">DevDMV</a> | Building the future of development</p>
        </div>
    </div>
</body>
</html>
                ''',
                'text_template': '''
Welcome to DevDMV, {{ user.first_name|default:user.username }}!

Hello {{ user.first_name|default:user.username }},

Welcome to DevDMV! We're excited to have you join our community of developers and creators.

Your account has been successfully created. You can now:
- Create and manage projects
- Access our comprehensive development tools
- Connect with other developers
- Track your progress and achievements

Get started: {{ login_url }}

If you have any questions or need assistance, don't hesitate to reach out to our support team.

Best regards,
The DevDMV Team

DevDMV | Building the future of development
{{ site_url }}
                ''',
                'available_variables': {
                    'user': 'User object with first_name, last_name, username, email',
                    'login_url': 'URL to the login page',
                    'site_name': 'Name of the site',
                    'site_url': 'Base URL of the site'
                },
                'is_default': True,
                'is_active': True
            },
            {
                'name': 'Project Created Notification',
                'email_type': 'project_created',
                'subject_template': 'Your project "{{ project.project_name }}" has been created!',
                'html_template': '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Project Created</title>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; margin: 0; padding: 0; background-color: #f4f4f4; }
        .container { max-width: 600px; margin: 0 auto; background-color: #ffffff; padding: 20px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        .header { text-align: center; background: linear-gradient(135deg, #28a745 0%, #20c997 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; margin: -20px -20px 20px -20px; }
        .content { padding: 20px 0; }
        .footer { text-align: center; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 14px; }
        .button { display: inline-block; background: #28a745; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; margin: 20px 0; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 Project Created Successfully!</h1>
        </div>
        <div class="content">
            <h2>Hello {{ project.user.first_name|default:project.user.username }}!</h2>
            <p>Great news! Your project <strong>"{{ project.project_name }}"</strong> has been successfully created.</p>
            <p><strong>Project Details:</strong></p>
            <ul>
                <li><strong>Name:</strong> {{ project.project_name }}</li>
                <li><strong>Status:</strong> {{ project.get_status_display }}</li>
                <li><strong>Created:</strong> {{ project.created_date|date:"F d, Y" }}</li>
            </ul>
            <div style="text-align: center;">
                <a href="{{ site_url }}/projects/{{ project.uuid }}/" class="button">View Project</a>
            </div>
            <p>You can now start working on your project and track its progress from your dashboard.</p>
        </div>
        <div class="footer">
            <p>Best regards,<br>The DevDMV Team</p>
        </div>
    </div>
</body>
</html>
                ''',
                'text_template': '''
Project Created Successfully!

Hello {{ project.user.first_name|default:project.user.username }},

Great news! Your project "{{ project.project_name }}" has been successfully created.

Project Details:
- Name: {{ project.project_name }}
- Status: {{ project.get_status_display }}
- Created: {{ project.created_date|date:"F d, Y" }}

View your project: {{ site_url }}/projects/{{ project.uuid }}/

You can now start working on your project and track its progress from your dashboard.

Best regards,
The DevDMV Team
                ''',
                'available_variables': {
                    'project': 'Project object with name, status, user, uuid, created_date',
                    'site_url': 'Base URL of the site'
                },
                'is_default': True,
                'is_active': True
            },
            {
                'name': 'Security Alert',
                'email_type': 'security_alert',
                'subject_template': 'Security Alert: {{ alert_type|title }} from {{ location|default:"Unknown Location" }}',
                'html_template': '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Security Alert</title>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; margin: 0; padding: 0; background-color: #f4f4f4; }
        .container { max-width: 600px; margin: 0 auto; background-color: #ffffff; padding: 20px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        .header { text-align: center; background: linear-gradient(135deg, #dc3545 0%, #fd7e14 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; margin: -20px -20px 20px -20px; }
        .content { padding: 20px 0; }
        .footer { text-align: center; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 14px; }
        .alert-box { background: #fff3cd; border: 1px solid #ffeaa7; border-radius: 5px; padding: 15px; margin: 20px 0; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔒 Security Alert</h1>
        </div>
        <div class="content">
            <h2>Hello {{ user.first_name|default:user.username }}!</h2>
            <div class="alert-box">
                <p><strong>Security Event:</strong> {{ alert_type|title }}</p>
                <p><strong>Time:</strong> {{ event_time|date:"F d, Y \a\\t g:i A" }}</p>
                <p><strong>IP Address:</strong> {{ ip_address }}</p>
                <p><strong>Location:</strong> {{ location|default:"Unknown" }}</p>
                {% if device_info %}<p><strong>Device:</strong> {{ device_info }}</p>{% endif %}
            </div>
            <p>If this was you, no action is needed. If you don't recognize this activity, please secure your account immediately by changing your password.</p>
        </div>
        <div class="footer">
            <p>Best regards,<br>The DevDMV Security Team</p>
        </div>
    </div>
</body>
</html>
                ''',
                'text_template': '''
Security Alert: {{ alert_type|title }}

Hello {{ user.first_name|default:user.username }},

We detected a security event on your account:

Event: {{ alert_type|title }}
Time: {{ event_time|date:"F d, Y \a\\t g:i A" }}
IP Address: {{ ip_address }}
Location: {{ location|default:"Unknown" }}
{% if device_info %}Device: {{ device_info }}{% endif %}

If this was you, no action is needed. If you don't recognize this activity, please secure your account immediately by changing your password.

Best regards,
The DevDMV Security Team
                ''',
                'available_variables': {
                    'user': 'User object',
                    'alert_type': 'Type of security alert',
                    'event_time': 'When the event occurred',
                    'ip_address': 'IP address of the event',
                    'location': 'Geographic location',
                    'device_info': 'Device information'
                },
                'is_default': True,
                'is_active': True
            }
        ]

        created_count = 0
        updated_count = 0

        for template_data in templates:
            template, created = EmailTemplate.objects.get_or_create(
                email_type=template_data['email_type'],
                defaults=template_data
            )
            
            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f'Created email template: {template.name}')
                )
            else:
                # Update existing template if it's not customized
                if template.name == template_data['name']:
                    for key, value in template_data.items():
                        if key != 'email_type':  # Don't update the key field
                            setattr(template, key, value)
                    template.save()
                    updated_count += 1
                    self.stdout.write(
                        self.style.WARNING(f'Updated email template: {template.name}')
                    )
                else:
                    self.stdout.write(
                        self.style.NOTICE(f'Skipped existing customized template: {template.name}')
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f'Email template initialization complete. '
                f'Created: {created_count}, Updated: {updated_count}'
            )
        )
