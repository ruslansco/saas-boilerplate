from django.contrib import admin
from .models import EmailLog, EmailClick, EmailUnsubscribe, SupportTicket


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ['email_type', 'to_email', 'subject', 'status', 'sent_at', 'opened_at']
    list_filter = ['email_type', 'status', 'sent_at']
    search_fields = ['to_email', 'subject', 'recipient__first_name', 'recipient__last_name']
    readonly_fields = ['uuid', 'sent_at', 'delivered_at', 'opened_at', 'clicked_at']
    date_hierarchy = 'sent_at'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('recipient')


@admin.register(EmailClick) 
class EmailClickAdmin(admin.ModelAdmin):
    list_display = ['email_log', 'url', 'ip_address', 'created_date']
    list_filter = ['created_date']
    search_fields = ['url', 'email_log__to_email']
    readonly_fields = ['created_date']


@admin.register(EmailUnsubscribe)
class EmailUnsubscribeAdmin(admin.ModelAdmin):
    list_display = ['user', 'email_type', 'unsubscribe_all', 'unsubscribe_marketing', 'created_date']
    list_filter = ['email_type', 'unsubscribe_all', 'unsubscribe_marketing', 'created_date']
    search_fields = ['user__email', 'user__first_name', 'user__last_name']
    readonly_fields = ['created_date']


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ['ticket_number', 'subject', 'user', 'category', 'priority', 'status', 'created_date']
    list_filter = ['category', 'priority', 'status', 'created_date']
    search_fields = ['ticket_number', 'subject', 'user__email', 'user__first_name', 'user__last_name']
    readonly_fields = ['uuid', 'ticket_number', 'created_date']
    
    fieldsets = (
        ('Ticket Info', {
            'fields': ('uuid', 'ticket_number', 'subject', 'description')
        }),
        ('User Info', {
            'fields': ('user', 'name', 'email')
        }),
        ('Classification', {
            'fields': ('category', 'priority', 'status')
        }),
        ('Assignment & Resolution', {
            'fields': ('assigned_to', 'resolution', 'resolved_at')
        }),
        ('Timestamps', {
            'fields': ('created_date',)
        }),
    )
