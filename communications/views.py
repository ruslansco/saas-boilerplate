from pyexpat.errors import messages
from django.shortcuts import redirect, render

from .models import Email
from .service import email_service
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
            
            # Use the email service to handle unsubscribe
            success = email_service.unsubscribe_user(
                email_uuid=None,  # No specific email UUID for general unsubscribe
                email_type=unsubscribe_type if unsubscribe_type != 'all' else None,
                reason=reason,
                request=request
            )
            
            if success:
                messages.success(request, 'You have been successfully unsubscribed.')
                return render(request, 'emails/unsubscribe_success.html', {
                    'email': email_address,
                    'type': unsubscribe_type
                })
            else:
                messages.error(request, 'Unable to process your unsubscribe request. Please try again.')
                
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


def email_unsubscribe_via_link(request, email_uuid):
    """Handle unsubscribe via email link with UUID"""
    try:
        # Get the email record
        email = Email.objects.get(uuid=email_uuid)
        
        if request.method == 'POST':
            unsubscribe_type = request.POST.get('type', email.email_type)
            reason = request.POST.get('reason', '')
            
            success = email_service.unsubscribe_user(
                email_uuid=str(email_uuid),
                email_type=unsubscribe_type,
                reason=reason,
                request=request
            )
            
            if success:
                return render(request, 'emails/unsubscribe_success.html', {
                    'email': email.to_email,
                    'type': unsubscribe_type,
                    'user': email.recipient
                })
            else:
                messages.error(request, 'Unable to process your unsubscribe request.')
        
        # Show unsubscribe confirmation page
        return render(request, 'emails/unsubscribe_confirm.html', {
            'email': email,
            'user': email.recipient
        })
        
    except Email.DoesNotExist:
        messages.error(request, 'Invalid unsubscribe link.')
        return redirect('communications:unsubscribe')
    except Exception as e:
        messages.error(request, 'An error occurred while processing your request.')
        return redirect('communications:unsubscribe')
################### End Email Management Views ##########################