
from django import forms
from django.db import transaction
from django.contrib.auth.models import Group
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator, validate_email
from django.conf import settings
from django.utils import timezone

import requests
import re 
from .models import User

def validate_recaptcha(data, debug=settings.DEBUG):
    if debug:
        return True
    recaptcha_response = data.get('g-recaptcha-response')
    if not recaptcha_response:
        raise ValidationError('reCAPTCHA response missing.')
    response = requests.post('https://www.google.com/recaptcha/api/siteverify', data={
        'secret': settings.GOOGLE_RECAPTCHA_SECRET_KEY,
        'response': recaptcha_response
    })
    result = response.json()
    if not result.get('success'):
        raise ValidationError('Invalid reCAPTCHA. Please try again.')
    return True

class RecaptchaFormMixin:
    def clean(self):
        cleaned_data = super().clean()
        validate_recaptcha(self.data)
        return cleaned_data
    
class HeaderSignInForm(forms.Form):
    email = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={
            'id': 'Email',
            'class': 'form-input',
            'placeholder': 'Enter Email',
            'required': True,
            'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
    max_length=50,
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={
            'id': 'Password',
            'class': 'form-input',
            'placeholder': 'Enter Password',
            'required': True,
            'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
    max_length=50,
    )
    def clean(self):
        cleaned_data = super().clean()
        if not settings.DEBUG:
            recaptcha_response = self.data.get('g-recaptcha-response')
            data = {
                'secret': settings.GOOGLE_RECAPTCHA_SECRET_KEY,
                'response': recaptcha_response
            }
            r = requests.post('https://www.google.com/recaptcha/api/siteverify', data=data)
            result = r.json()
            if not result.get('success'):
                self.add_error(None, 'Invalid reCAPTCHA. Please try again.')
        return cleaned_data
     
class SignInForm(RecaptchaFormMixin, forms.Form):
    email = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={
            'id': 'Email',
            'class': 'form-input ltr:rounded-r-none rtl:rounded-l-none',
            'placeholder': 'Enter Email',
            'required': True,
            'x-model': 'userEmail',
            'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
        max_length=50,
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={
            'id': 'Password',
            'class': 'form-input ltr:rounded-r-none rtl:rounded-l-none',
            'placeholder': 'Enter Password',
            'required': True,
            'x-model': 'userPassword',
            'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
        max_length=50,
    )
    
class SignUpForm(RecaptchaFormMixin, forms.Form):
    first_name = forms.CharField(
        label='First Name', 
        min_length=2, 
        max_length=30, 
        widget=forms.TextInput(attrs={
            'id': 'FirstName', 
            'class': 'form-input ps-10 ltr:rounded-r-none rtl:rounded-l-none', 
            'placeholder': 'First Name', 
            'required': True,
            'x-model': 'userFirstName',
             'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
    )
    last_name = forms.CharField(
        label='Last Name', 
        min_length=2, 
        max_length=30, 
        widget=forms.TextInput(attrs={
            'id': 'LastName', 
            'class': 'form-input ps-10 ltr:rounded-r-none rtl:rounded-l-none', 
            'placeholder': 'Last Name', 
            'required': True,
            'x-model': 'userLastName',
             'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
    )
    email = forms.EmailField(
        label='Email', 
        min_length=5, 
        max_length=50, 
        widget=forms.EmailInput(attrs={
            'id': 'Email', 
            'class': 'form-input ps-10 ', 
            'placeholder': 'Email', 
            'required': True,
            'x-model': 'userEmail',
            'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
    )
    password = forms.CharField(
        label='Password', 
        widget=forms.PasswordInput(attrs={
            'id': 'Password', 
            'class': 'form-input ps-10', 
            'placeholder': 'Enter Password', 
            'required': True,
            'x-model': 'userPassword',
            'style': 'padding-inline-start: 2.5rem; ltr:rounded-r-none rtl:rounded-l-none placeholder:text-white-dark',
        }),
    max_length=50,
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        try:
            validate_email(email)
        except ValidationError:
            raise forms.ValidationError('Invalid email format.')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('A user with this email already exists. Please click "Recover Account" to reset your password.')
        return email

    def clean_password(self):
        password = self.cleaned_data.get('password')
        try:
            validate_password(password)
        except ValidationError as e:
            raise forms.ValidationError(e.messages)
        return password


class PasswordResetForm(RecaptchaFormMixin, forms.Form):
    email = forms.EmailField(
    label='Email',
    widget=forms.EmailInput(attrs={
        'id': 'Email',
        'class': 'form-input ps-10 placeholder:text-white-dark',
        'placeholder': 'Enter Email',
        'required': True,
    }),
    max_length=50,
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if not User.objects.filter(email=email).exists():
            raise forms.ValidationError("No user is associated with this email address.")
        return email


class NewPasswordForm(forms.Form):
    new_password = forms.CharField(
        label='New Password',
        widget=forms.PasswordInput(attrs={
            'id': 'new_password', 
            'class': 'form-input placeholder:text-white-dark',
            'placeholder': 'Enter new password',
            'required': True,
        }),
        max_length=50,
    )
    confirm_password = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(attrs={
            'id': 'confirm_password', 
            'class': 'form-input placeholder:text-white-dark', 
            'placeholder': 'Confirm new password',
            'required': True,
        }),
        max_length=50,
    )

    def clean_new_password(self):
        new_password = self.cleaned_data.get('new_password')
        try:
            validate_password(new_password)
        except ValidationError as e:
            raise forms.ValidationError(e.messages)
        return new_password

    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get("new_password")
        confirm_password = cleaned_data.get("confirm_password")

        if new_password and confirm_password and new_password != confirm_password:
            self.add_error('confirm_password', "Passwords do not match.")
        
        if not settings.DEBUG:
            recaptcha_response = self.data.get('g-recaptcha-response')
            data = {
                'secret': settings.GOOGLE_RECAPTCHA_SECRET_KEY,
                'response': recaptcha_response
            }
            r = requests.post('https://www.google.com/recaptcha/api/siteverify', data=data)
            result = r.json()
            if not result.get('success'):
                self.add_error(None, 'Invalid reCAPTCHA. Please try again.')
        
        return cleaned_data


class VerificationForm(forms.Form):
    token = forms.CharField(
        label='Verification Token',
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'Enter your verification token',
            'required': True
        }),
        max_length=64,  # Adjust the length based on your token's length
    )


class PasswordResetNewPasswordForm(forms.Form):
    """Password reset form without captcha validation since user already validated via email token"""
    new_password = forms.CharField(
        label='New Password',
        widget=forms.PasswordInput(attrs={
            'id': 'new_password', 
            'class': 'form-input placeholder:text-white-dark',
            'placeholder': 'Enter new password',
            'required': True,
        }),
        max_length=50,
    )
    confirm_password = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(attrs={
            'id': 'confirm_password', 
            'class': 'form-input placeholder:text-white-dark', 
            'placeholder': 'Confirm new password',
            'required': True,
        }),
        max_length=50,
    )

    def clean_new_password(self):
        new_password = self.cleaned_data.get('new_password')
        try:
            validate_password(new_password)
        except ValidationError as e:
            raise forms.ValidationError(e.messages)
        return new_password

    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get("new_password")
        confirm_password = cleaned_data.get("confirm_password")

        if new_password and confirm_password and new_password != confirm_password:
            self.add_error('confirm_password', "Passwords do not match.")
        
        # No captcha validation for password reset
        return cleaned_data
    

class EditUserForm(forms.ModelForm):
    first_name = forms.CharField(label='First Name', min_length=2, max_length=30, required=False, widget=forms.TextInput(attrs={'id': 'userFirstName', 'class': 'form-input', 'placeholder': 'Enter First Name', 'required': ''}))
    last_name = forms.CharField(label='Last Name', min_length=2, max_length=30, required=False, widget=forms.TextInput(attrs={'id': 'userLastName', 'class': 'form-input', 'placeholder': 'Enter Last Name', 'required': ''}))
    email = forms.EmailField(label='Email', min_length=5, max_length=50, required=False, widget=forms.EmailInput(attrs={'id': 'userEmail', 'class': 'form-input flex-1', 'placeholder': 'Enter Email', 'required': ''}))
    username = forms.CharField(label='Username', min_length=3, max_length=50, required=False, widget=forms.TextInput(attrs={'id': 'userUsername', 'class': 'form-input', 'placeholder': '(Enter New Username)', 'required': ''}))
    phone_number = forms.CharField(label='Phone Number', validators=[RegexValidator(r'^\+?1?\d{9,15}$', 'Enter a valid phone number.')],
                                required=False, widget=forms.TextInput(attrs={'id': 'UserPhoneNumber', 'class': 'form-input', 'placeholder': '(XXX) XXX-XXXX'}))
    role = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={'id': 'userRole', 'class': 'selectize'})
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Store original values for comparison
        self.original_values = {}
        if self.instance and self.instance.pk:
            for field_name in self.fields.keys():
                if field_name != 'role':
                    self.original_values[field_name] = getattr(self.instance, field_name, None) or ''
            self.original_roles = set(self.instance.groups.all())
        else:
            self.original_roles = set()
    
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone_number', 'username', 'role']
    
    def get_changed_fields(self):
        """Return a list of field names that have been changed"""
        changed_fields = []
        
        if not hasattr(self, 'cleaned_data'):
            return changed_fields
            
        for field_name in self.fields.keys():
            if field_name == 'role':
                continue
                
            original_value = self.original_values.get(field_name, '')
            new_value = self.cleaned_data.get(field_name, '') or ''
            
            if str(original_value).strip() != str(new_value).strip():
                changed_fields.append(field_name)
        
        # Check role changes
        if hasattr(self, 'cleaned_data') and 'role' in self.cleaned_data:
            new_roles = set(self.cleaned_data['role'])
            if self.original_roles != new_roles:
                changed_fields.append('role')
        
        return changed_fields
    
    def clean_email(self):
        email = self.cleaned_data.get('email', None)
        if email:
            try:
                validate_email(email)
            except ValidationError:
                raise forms.ValidationError(('Invalid email address'))
            
            # Only check for duplicates if the email has actually changed
            current_email = getattr(self.instance, 'email', None)
            if email != current_email and User.objects.filter(email=email).exists():
                raise forms.ValidationError('Error: This email address is not available, please supply a different email address.')
        return email
      
    def clean_username(self):
        username = self.cleaned_data.get('username', None)
        if username:
            # Only check for duplicates if the username has actually changed
            current_username = getattr(self.instance, 'username', None)
            if username != current_username and User.objects.filter(username=username).exists():
                raise forms.ValidationError('Error: This username is not available, please supply a different username.')
        return username
    
    def clean_phone_number(self):
        phone_number = self.cleaned_data.get('phone_number', None)
        if phone_number:
            pattern = re.compile(r'^\+?1?\d{10}$')
            if not re.match(pattern, phone_number):
                raise forms.ValidationError('Error: Enter a valid phone number.')
            return phone_number
    
    def clean_role(self):
        role = self.cleaned_data.get('role', None)
        if role:
            try:
                Group.objects.get(name=role)
            except Group.DoesNotExist:
                raise forms.ValidationError('Error: Selected role does not exist.')
        return role
    
    def save(self, commit=True):
        user = super().save(commit=False)
        
        # Get the list of changed fields
        changed_fields = []
        for field_name in self.fields.keys():
            if field_name == 'role':  # Handle role separately
                continue
                
            original_value = self.original_values.get(field_name, '')
            new_value = self.cleaned_data.get(field_name, '') or ''
            
            if str(original_value).strip() != str(new_value).strip():
                changed_fields.append(field_name)

        # Always update full_name if first_name or last_name changed
        if 'first_name' in changed_fields or 'last_name' in changed_fields:
            user.full_name = f"{user.first_name} {user.last_name}".strip()
            if 'full_name' not in changed_fields:
                changed_fields.append('full_name')

        # Handle role changes separately (many-to-many field)
        role_changed = False
        if 'role' in self.cleaned_data:
            new_roles = set(self.cleaned_data['role'])
            if self.original_roles != new_roles:
                role_changed = True

        if commit:
            # Only save if there are actual changes
            if changed_fields or role_changed:
                with transaction.atomic():
                    if changed_fields:
                        user.save(update_fields=changed_fields)
                    
                    # Update roles if they changed
                    if role_changed:
                        user.groups.set(self.cleaned_data['role'])
        
        return user

class UserSocialMediaForm(forms.Form):
    linkedin_url = forms.URLField(label='LinkedIn URL', required=False, widget=forms.URLInput(attrs={'class': 'form-input ltr:rounded-r-none rtl:rounded-l-none', 'placeholder': 'https://linkedin.com/in/your-username'}))
    facebook_url = forms.URLField(label='Facebook URL', required=False, widget=forms.URLInput(attrs={'class': 'form-input ltr:rounded-r-none rtl:rounded-l-none', 'placeholder': 'https://facebook.com/your-username'}))
    twitter_url = forms.URLField(label='Twitter URL', required=False, widget=forms.URLInput(attrs={'class': 'form-input ltr:rounded-r-none rtl:rounded-l-none', 'placeholder': 'https://twitter.com/your-username'}))
    github_url = forms.URLField(label='GitHub URL', required=False, widget=forms.URLInput(attrs={'class': 'form-input ltr:rounded-r-none rtl:rounded-l-none', 'placeholder': 'https://github.com/your-username'}))
    class Meta:
        model = User
        fields = ['linkedin_url', 'facebook_url', 'twitter_url', 'github_url']


class UserUsernameForm(forms.Form):
    username = forms.CharField(label='Username', required=False, widget=forms.TextInput(attrs={'id': 'userUsername', 'class': 'form-input ltr:rounded-r-none rtl:rounded-l-none', 'placeholder': 'Enter New Username'}))
   
    class Meta:
        model = User
        fields = ['username']
        
class UserProfileImageForm(forms.Form):
    profile_picture = forms.ImageField(required=True, error_messages={'required': 'Please upload an image.'})
    def clean_profile_picture(self):
        image = self.cleaned_data.get('profile_picture')
        if image:
            if not image.content_type in ['image/jpeg', 'image/png', 'image/jpg']:
                raise forms.ValidationError('File type is not supported. Please upload a JPEG, PNG, or JPG image.')
            if image.size > 5 * 1024 * 1024:  # 5MB limit
                raise forms.ValidationError('Image file too large ( > 5MB ).')
        return image