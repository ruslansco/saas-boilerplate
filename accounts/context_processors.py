from .forms import HeaderSignInForm

def header_form_context_processor(request):
    """Make HeaderSignInForm globally available in all templates"""
    return {
        'header_sign_in_form': HeaderSignInForm()
    }
