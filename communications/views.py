from pyexpat.errors import messages
from django.shortcuts import redirect, render

from .models import EmailLog
# Simplified email system - no complex service needed
from accounts.models import User

# Create your views here.
#################### Email Management Views ########################
def email_unsubscribe(request):
    """Handle general email unsubscribe page"""
    if request.method == 'POST':
        email_address = request.POST.get('email')
        unsubscribe_type = request.POST.get('type', 'all')
        reason = request.POST.get('reason', '')
        
        if not email_address:
            messages.error(request, 'Email address is required.')
            return render(request, 'emails/unsubscribe.html')
        
        try:
            user = User.objects.get(email=email_address)
            
            # Simple unsubscribe handling
            from .models import EmailUnsubscribe
            EmailUnsubscribe.objects.get_or_create(
                user=user,
                email_type=unsubscribe_type if unsubscribe_type != 'all' else None,
                defaults={
                    'reason': reason,
                    'unsubscribe_all': unsubscribe_type == 'all',
                    'unsubscribe_marketing': unsubscribe_type in ['newsletter', 'marketing'],
                    'unsubscribe_notifications': unsubscribe_type in ['notifications'],
                }
            )
            
            messages.success(request, 'You have been successfully unsubscribed.')
            return render(request, 'emails/unsubscribe_success.html', {
                'email': email_address,
                'type': unsubscribe_type
            })
                
        except User.DoesNotExist:
            # Even if user doesn't exist, show success to prevent email enumeration
            messages.success(request, 'You have been successfully unsubscribed.')
            return render(request, 'emails/unsubscribe_success.html', {
                'email': email_address,
                'type': unsubscribe_type
            })
        except Exception as e:
            messages.error(request, 'An error occurred while processing your request.')
    
    return render(request, 'emails/unsubscribe.html')


def email_unsubscribe_confirm(request, email_uuid):
    """Handle unsubscribe via email link with UUID"""
    try:
        # Get the email record
        email_log = EmailLog.objects.get(uuid=email_uuid)
        
        if request.method == 'POST':
            unsubscribe_type = request.POST.get('type', email_log.email_type)
            reason = request.POST.get('reason', '')
            
            # Simple unsubscribe without complex service
            from .models import EmailUnsubscribe
            EmailUnsubscribe.objects.get_or_create(
                user=email_log.recipient,
                email_type=unsubscribe_type,
                defaults={
                    'email_log': email_log,
                    'reason': reason,
                    'unsubscribe_all': unsubscribe_type == 'all',
                    'unsubscribe_marketing': unsubscribe_type in ['newsletter', 'marketing'],
                    'unsubscribe_notifications': unsubscribe_type in ['notifications'],
                }
            )
            
            return render(request, 'emails/unsubscribe_success.html', {
                'email': email_log.to_email,
                'type': unsubscribe_type,
                'user': email_log.recipient
            })
        
        # Show unsubscribe confirmation page
        return render(request, 'emails/unsubscribe_confirm.html', {
            'email_log': email_log,
            'user': email_log.recipient
        })
        
    except EmailLog.DoesNotExist:
        messages.error(request, 'Invalid unsubscribe link.')
        return redirect('communications:unsubscribe')
    except Exception as e:
        messages.error(request, 'An error occurred while processing your request.')
        return redirect('communications:unsubscribe')
################### End Email Management Views ##########################