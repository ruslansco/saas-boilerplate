from django.urls import path
from . import views

urlpatterns = [
    # Email Management
    path('email/unsubscribe/', views.email_unsubscribe, name='unsubscribe'),
    path('email/unsubscribe/<uuid:email_uuid>/', views.email_unsubscribe_via_link, name='unsubscribe_via_link'),
    
]