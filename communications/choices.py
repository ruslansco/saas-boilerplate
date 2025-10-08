
# Email-related choices
EMAIL_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('scheduled', 'Scheduled'),
    ('sent', 'Sent'),
    ('delivered', 'Delivered'),
    ('opened', 'Opened'),
    ('clicked', 'Clicked'),
    ('bounced', 'Bounced'),
    ('failed', 'Failed'),
    ('unsubscribed', 'Unsubscribed'),
]

EMAIL_TYPE_CHOICES = [
    ('welcome', 'Welcome Email'),
    ('email_verification', 'Email Verification'),
    ('password_reset', 'Password Reset'),
    ('password_changed', 'Password Changed'),
    ('email_changed', 'Email Changed'),
    ('new_login_alert', 'New Login Alert'),
    
    # Team-related emails
    ('team_invitation', 'Team Invitation'),
    ('team_invitation_accepted', 'Team Invitation Accepted'),
    ('team_invitation_declined', 'Team Invitation Declined'),
    ('team_member_added', 'Team Member Added'),
    ('team_member_removed', 'Team Member Removed'),
    ('team_role_changed', 'Team Role Changed'),
    ('team_created', 'Team Created'),
    
    # Project notifications
    ('project_notification', 'Project Notification'),
    ('project_created', 'Project Created'),
    ('project_submitted', 'Project Submitted'),
    ('project_completed', 'Project Completed'),
    
    # General
    ('contact_response', 'Contact Response'),
    ('newsletter', 'Newsletter'),
    ('security_alert', 'Security Alert'),
    ('subscription_notification', 'Subscription Notification'),
    ('payment_confirmation', 'Payment Confirmation'),
    ('custom', 'Custom Email'),
]

EMAIL_PRIORITY_CHOICES = [
    ('low', 'Low'),
    ('normal', 'Normal'),
    ('high', 'High'),
    ('urgent', 'Urgent'),
]

# Support Ticket choices
SUPPORT_TICKET_STATUS_CHOICES = [
    ('open', 'Open'),
    ('in_progress', 'In Progress'),
    ('waiting_response', 'Waiting for Response'),
    ('resolved', 'Resolved'),
    ('closed', 'Closed'),
]

SUPPORT_TICKET_PRIORITY_CHOICES = [
    ('low', 'Low'),
    ('medium', 'Medium'),
    ('high', 'High'),
]

SUPPORT_TICKET_CATEGORY_CHOICES = [
    ('technical', 'Technical Support'),
    ('billing', 'Billing & Payments'),
    ('general', 'General Questions'),
    ('feature', 'Feature Request'),
    ('bug', 'Bug Report'),
]