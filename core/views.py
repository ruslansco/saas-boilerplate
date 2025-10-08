from django.shortcuts import redirect, render
from accounts.views import signin_header


# Create your views here.
def index(request):
    if request.method == 'POST':
        # Redirect POST requests to the dedicated signin_header endpoint
        return signin_header(request)
    else:
        # Check if user is authenticated
        if request.user.is_authenticated:
           return render(request, 'index.html')  # Show dashboard for logged-in users

        # For non-authenticated users, show landing page
        return render(request, 'index.html')
