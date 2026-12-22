"""Forms for authentication, patient self-registration, profile edit, and admin doctor creation."""
from django import forms
from django.contrib.auth.forms import UserCreationForm

from apps.accounts.models import PatientProfile, User
from apps.doctors.models import Department, DoctorProfile


class LoginForm(forms.Form):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"placeholder": "you@example.com", "autocomplete": "email"})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"placeholder": "Enter your password", "autocomplete": "current-password"})
    )


class PatientRegisterForm(UserCreationForm):
    """Self-registration form strictly creates PATIENT accounts only."""

    full_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"placeholder": "e.g. Sita Sharma"}))
    phone = forms.CharField(max_length=25, required=True, widget=forms.TextInput(attrs={"placeholder": "+977-98XXXXXXXX"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"placeholder": "you@example.com"}))

    class Meta:
        model = User
        fields = ("full_name", "email", "phone", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = User.Role.PATIENT  # Hard-coded: only patients can self-register
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
            PatientProfile.objects.get_or_create(user=user)
        return user


class UserBasicEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("full_name", "phone")


class PatientProfileForm(forms.ModelForm):
    class Meta:
        model = PatientProfile
        fields = (
            "date_of_birth",
            "gender",
            "blood_group",
            "address",
            "emergency_contact_name",
            "emergency_contact_phone",
        )
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "address": forms.TextInput(attrs={"placeholder": "Municipality / Ward / District"}),
        }


class AdminCreateDoctorForm(forms.Form):
    """Admin-only form to create a Doctor user, DoctorProfile, and default schedule."""

    full_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"placeholder": "Dr. Ram Bahadur Thapa"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"placeholder": "doctor@swasthyaclinic.local"}))
    phone = forms.CharField(max_length=25, required=False, widget=forms.TextInput(attrs={"placeholder": "+977-98XXXXXXXX"}))
    department = forms.ModelChoiceField(queryset=Department.objects.filter(is_active=True).order_by("name"))
    specialization = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"placeholder": "e.g. Internal Medicine"}))
    qualification = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"placeholder": "e.g. MBBS, MD"}))
    nmc_number = forms.CharField(
        max_length=50,
        required=False,
        label="NMC License No.",
        widget=forms.TextInput(attrs={"placeholder": "e.g. NMC-12345"}),
    )
    consultation_fee = forms.DecimalField(max_digits=8, decimal_places=2, initial=500.00, min_value=0)
    bio = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={"placeholder": "Temporary password (min 8 chars)"}),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("A user with this email already exists.")
        return email


class AdminEditUserForm(forms.ModelForm):
    """Admin can edit basic user info and active flag without exposing medical records."""

    class Meta:
        model = User
        fields = ("full_name", "phone", "is_active")
