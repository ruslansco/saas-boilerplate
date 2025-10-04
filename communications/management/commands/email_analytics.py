from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from ...models import Email, User


class Command(BaseCommand):
    help = 'Generate email campaign performance report'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Number of days to analyze (default: 7)',
        )
        parser.add_argument(
            '--email-type',
            type=str,
            help='Filter by specific email type',
        )
        parser.add_argument(
            '--format',
            choices=['table', 'csv'],
            default='table',
            help='Output format (default: table)',
        )

    def handle(self, *args, **options):
        days = options['days']
        email_type = options['email_type']
        output_format = options['format']
        
        # Get email statistics
        stats = Email.get_campaign_stats(email_type=email_type, days=days)
        
        # Get user engagement summary
        since = timezone.now() - timedelta(days=days)
        emails_query = Email.objects.filter(sent_at__gte=since)
        
        if email_type:
            emails_query = emails_query.filter(email_type=email_type)
        
        # Top engaged users
        top_users = []
        user_engagement = {}
        
        for email in emails_query.select_related('recipient'):
            user = email.recipient
            if user not in user_engagement:
                user_engagement[user] = {'sent': 0, 'opened': 0, 'clicked': 0}
            
            user_engagement[user]['sent'] += 1
            if email.opened_at:
                user_engagement[user]['opened'] += 1
            if email.clicked_at:
                user_engagement[user]['clicked'] += 1
        
        # Calculate engagement scores
        for user, data in user_engagement.items():
            engagement_score = 0
            if data['sent'] > 0:
                engagement_score = ((data['opened'] * 0.5) + (data['clicked'] * 1.0)) / data['sent']
            
            top_users.append({
                'user': user,
                'engagement_score': engagement_score,
                'data': data
            })
        
        top_users.sort(key=lambda x: x['engagement_score'], reverse=True)
        
        if output_format == 'table':
            self.display_table_format(stats, top_users[:10], days, email_type)
        else:
            self.display_csv_format(stats, top_users, days, email_type)

    def display_table_format(self, stats, top_users, days, email_type):
        type_filter = f" ({email_type})" if email_type else ""
        
        self.stdout.write(
            self.style.SUCCESS(f'\n📧 Email Campaign Report - Last {days} days{type_filter}\n')
        )
        
        # Overall statistics
        self.stdout.write(self.style.HTTP_INFO('📊 Overall Statistics:'))
        self.stdout.write(f"   Emails Sent:      {stats['sent']}")
        self.stdout.write(f"   Delivered:        {stats['delivered']} ({stats['delivery_rate']}%)")
        self.stdout.write(f"   Opened:           {stats['opened']} ({stats['open_rate']}%)")
        self.stdout.write(f"   Clicked:          {stats['clicked']} ({stats['click_rate']}%)")
        
        # Top engaged users
        if top_users:
            self.stdout.write(f'\n{self.style.HTTP_INFO("🏆 Top Engaged Users:")}\n')
            self.stdout.write(f"{'Rank':<5} {'User':<25} {'Score':<10} {'Sent':<8} {'Opened':<8} {'Clicked':<8}")
            self.stdout.write('-' * 70)
            
            for i, user_data in enumerate(top_users, 1):
                user = user_data['user']
                score = user_data['engagement_score']
                data = user_data['data']
                
                self.stdout.write(
                    f"{i:<5} {user.display_name[:24]:<25} {score:.2f}      "
                    f"{data['sent']:<8} {data['opened']:<8} {data['clicked']:<8}"
                )

    def display_csv_format(self, stats, top_users, days, email_type):
        import csv
        import sys
        
        writer = csv.writer(sys.stdout)
        
        # Write header
        writer.writerow(['Report Type', 'Email Campaign Analytics'])
        writer.writerow(['Period', f'Last {days} days'])
        writer.writerow(['Email Type', email_type or 'All'])
        writer.writerow([])
        
        # Write overall stats
        writer.writerow(['Metric', 'Value'])
        writer.writerow(['Emails Sent', stats['sent']])
        writer.writerow(['Delivered', f"{stats['delivered']} ({stats['delivery_rate']}%)"])
        writer.writerow(['Opened', f"{stats['opened']} ({stats['open_rate']}%)"])
        writer.writerow(['Clicked', f"{stats['clicked']} ({stats['click_rate']}%)"])
        writer.writerow([])
        
        # Write user engagement
        writer.writerow(['User', 'Email', 'Engagement Score', 'Sent', 'Opened', 'Clicked'])
        for user_data in top_users:
            user = user_data['user']
            score = user_data['engagement_score']
            data = user_data['data']
            
            writer.writerow([
                user.display_name,
                user.email,
                f'{score:.2f}',
                data['sent'],
                data['opened'],
                data['clicked']
            ])
