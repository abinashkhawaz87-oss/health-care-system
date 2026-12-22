"""Forms for Department, DoctorProfile, and Availability management."""
from django import forms

from apps.doctors.models import Availability, Department, DoctorProfile


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ("name", "description", "is_active")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class DoctorProfileSelfForm(forms.ModelForm):
    """Fields a doctor may update on their own profile."""

    class Meta:
        model = DoctorProfile
        fields = ("qualification", "specialization", "bio")
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 3}),
        }


class DoctorProfileAdminForm(forms.ModelForm):
    """Fields an admin may update on a doctor profile."""

    class Meta:
        model = DoctorProfile
        fields = ("department", "specialization", "qualification", "nmc_number", "consultation_fee", "bio", "is_active")
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 3}),
        }


class AvailabilityForm(forms.ModelForm):
    class Meta:
        model = Availability
        fields = ("day_of_week", "start_time", "end_time", "slot_duration_minutes", "is_active")
        widgets = {
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }
