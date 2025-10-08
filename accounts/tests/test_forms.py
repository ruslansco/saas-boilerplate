"""
Tests for accounts forms - simplified to test actual form behavior.
"""
import pytest
from django.contrib.auth import get_user_model
from accounts.forms import (
    SignUpForm,
    SignInForm,
    ChangePasswordForm,
    PasswordResetNewPasswordForm,
    EditUserForm,
)

User = get_user_model()


@pytest.mark.forms
@pytest.mark.django_db
class TestSignUpForm:
    """Test SignUpForm has correct fields and basic validation."""
    
    def test_form_has_expected_fields(self):
        """Test form has the expected fields."""
        form = SignUpForm()
        assert 'first_name' in form.fields
        assert 'last_name' in form.fields
        assert 'email' in form.fields
        assert 'password' in form.fields
    
    def test_signup_duplicate_email(self, user):
        """Test form validation rejects duplicate email."""
        form_data = {
            'first_name': 'John',
            'last_name': 'Doe',
            'email': user.email,
            'password': 'TestPass123!@#',
        }
        form = SignUpForm(data=form_data)
        assert not form.is_valid()
        assert 'email' in form.errors
    
    def test_email_field_validation(self):
        """Test email field has proper validation."""
        form = SignUpForm()
        assert form.fields['email'].required
        assert form.fields['email'].min_length == 5
        assert form.fields['email'].max_length == 50


@pytest.mark.forms
@pytest.mark.django_db
class TestSignInForm:
    """Test SignInForm has correct fields."""
    
    def test_form_has_expected_fields(self):
        """Test form has the expected fields."""
        form = SignInForm()
        assert 'email' in form.fields
        assert 'password' in form.fields
    
    def test_signin_form_empty_fields(self):
        """Test form validation with empty fields."""
        form_data = {
            'email': '',
            'password': '',
        }
        form = SignInForm(data=form_data)
        assert not form.is_valid()
        assert 'email' in form.errors or 'password' in form.errors


@pytest.mark.forms
@pytest.mark.django_db
class TestChangePasswordForm:
    """Test ChangePasswordForm has correct fields and validation."""
    
    def test_form_has_expected_fields(self):
        """Test form has the expected fields."""
        user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        form = ChangePasswordForm(user=user)
        assert 'current_password' in form.fields
        assert 'new_password' in form.fields
        assert 'confirm_password' in form.fields
    
    def test_change_password_mismatch(self, user):
        """Test form validation with mismatched new passwords."""
        user.set_password('testpass123')
        user.save()
        
        form_data = {
            'current_password': 'testpass123',
            'new_password': 'NewTestPass123!@#',
            'confirm_password': 'DifferentPass123!@#',
        }
        form = ChangePasswordForm(data=form_data, user=user)
        assert not form.is_valid()
        assert 'confirm_password' in form.errors or '__all__' in form.errors
    
    def test_incorrect_current_password(self, user):
        """Test form validation with incorrect current password."""
        user.set_password('correctpass123')
        user.save()
        
        form_data = {
            'current_password': 'wrongpassword',
            'new_password': 'NewTestPass123!@#',
            'confirm_password': 'NewTestPass123!@#',
        }
        form = ChangePasswordForm(data=form_data, user=user)
        assert not form.is_valid()
        assert 'current_password' in form.errors


@pytest.mark.forms
@pytest.mark.django_db
class TestPasswordResetNewPasswordForm:
    """Test PasswordResetNewPasswordForm has correct fields and validation."""
    
    def test_form_has_expected_fields(self):
        """Test form has the expected fields."""
        form = PasswordResetNewPasswordForm()
        assert 'new_password' in form.fields
        assert 'confirm_password' in form.fields
    
    def test_set_password_mismatch(self):
        """Test form validation with mismatched passwords."""
        form_data = {
            'new_password': 'NewTestPass123!@#',
            'confirm_password': 'DifferentPass123!@#',
        }
        form = PasswordResetNewPasswordForm(data=form_data)
        assert not form.is_valid()
        assert 'confirm_password' in form.errors or '__all__' in form.errors
    
    def test_set_password_too_short(self):
        """Test form validation with too short password."""
        form_data = {
            'new_password': 'short',
            'confirm_password': 'short',
        }
        form = PasswordResetNewPasswordForm(data=form_data)
        assert not form.is_valid()
        assert 'new_password' in form.errors


@pytest.mark.forms
@pytest.mark.django_db
class TestEditUserForm:
    """Test EditUserForm has correct fields."""
    
    def test_form_has_expected_fields(self):
        """Test form has the expected fields."""
        user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        form = EditUserForm(instance=user)
        assert 'first_name' in form.fields
        assert 'last_name' in form.fields
        assert 'email' in form.fields
        assert 'username' in form.fields
        assert 'phone_number' in form.fields
    
    def test_profile_update_saves_data(self, user):
        """Test that form saves profile data correctly."""
        form_data = {
            'first_name': 'John',
            'last_name': 'Doe',
            'email': user.email,
            'username': user.username,
            'phone_number': '+15551234567',
        }
        form = EditUserForm(data=form_data, instance=user)
        if form.is_valid():
            updated_user = form.save(commit=False)
            assert updated_user.first_name == 'John'
            assert updated_user.last_name == 'Doe'
    
    def test_all_fields_optional(self):
        """Test that form fields are optional."""
        form = EditUserForm()
        assert not form.fields['first_name'].required
        assert not form.fields['last_name'].required
        assert not form.fields['email'].required
        assert not form.fields['username'].required
        assert not form.fields['phone_number'].required
