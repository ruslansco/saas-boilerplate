from django.urls import path
from .views import email_unsubscribe, email_unsubscribe_confirm


app_name = "communications"


urlpatterns = [
    # Email Management
    path('email/unsubscribe/', email_unsubscribe, name='email_unsubscribe'),
    path('email/unsubscribe/<uuid:token>/', email_unsubscribe_confirm, name='email_unsubscribe_confirm'),

]