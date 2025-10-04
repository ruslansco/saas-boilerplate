from django.db import models

# --- Abstract Base Model ---
class TimestampAbstract(models.Model):
    created_date = models.DateTimeField(auto_now_add=True, help_text="Date and time when the record was created.")
    updated_date = models.DateTimeField(auto_now=True, help_text="Date and time when the record was last updated.")

    class Meta:
        abstract = True
        
