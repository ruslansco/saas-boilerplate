from django.shortcuts import redirect, render
from accounts.views import header_signin


# Create your views here.
def index(request):
    if request.method == 'POST':
        # Redirect POST requests to the dedicated header_signin endpoint
        return header_signin(request)
    else:
        # Check if user is authenticated
        if request.user.is_authenticated:
           return render(request, 'index.html')  # Show dashboard for logged-in users

        # For non-authenticated users, show landing page
        return render(request, 'index.html')
