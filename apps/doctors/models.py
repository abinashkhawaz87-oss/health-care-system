"""Models for Department, DoctorProfile, and weekly Availability."""
from datetime import datetime, timedelta

from django.core.exceptions import ValidationError
from django.db import models

from apps.accounts.models import User


class Department(models.Model):
    """Clinical department or specialty (e.g., General Medicine, Pediatrics)."""

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class DoctorProfile(models.Model):
    """Profile information for a Doctor user."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="doctor_profile")
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="doctors")
    specialization = models.CharField(max_length=150)
    qualification = models.CharField(max_length=150)
    nmc_number = models.CharField(max_length=50, blank=True, verbose_name="NMC Registration No.")
    consultation_fee = models.DecimalField(max_digits=8, decimal_places=2, default=500.00)
    bio = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["user__full_name"]

    def __str__(self):
        return f"{self.user.full_name} — {self.department.name}"


class Availability(models.Model):
    """Recurring weekly clinic schedule for a doctor.

    Uses Python's date.weekday() convention:
    Monday=0, Tuesday=1, Wednesday=2, Thursday=3, Friday=4, Saturday=5, Sunday=6.
    In Nepal clinics, Saturday (5) is typically off by default.
    """

    class DayOfWeek(models.IntegerChoices):
        SUNDAY = 6, "Sunday"
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"

    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name="availabilities")
    day_of_week = models.IntegerField(choices=DayOfWeek.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_duration_minutes = models.PositiveIntegerField(default=30)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["day_of_week", "start_time"]
        verbose_name_plural = "Availabilities"

    def __str__(self):
        return (
            f"{self.doctor.user.full_name} | {self.get_day_of_week_display()} "
            f"{self.start_time.strftime('%H:%M')}–{self.end_time.strftime('%H:%M')}"
        )

    def clean(self):
        super().clean()
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError("End time must be after start time.")
        if self.slot_duration_minutes < 10 or self.slot_duration_minutes > 180:
            raise ValidationError("Slot duration must be between 10 and 180 minutes.")
        if self.doctor_id and self.day_of_week is not None and self.start_time and self.end_time and self.is_active:
            overlapping = Availability.objects.filter(
                doctor_id=self.doctor_id,
                day_of_week=self.day_of_week,
                is_active=True,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time,
            )
            if self.pk:
                overlapping = overlapping.exclude(pk=self.pk)
            if overlapping.exists():
                raise ValidationError(
                    "This schedule overlaps with an existing active availability window on the same day."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def generate_slots(self, target_date):
        """Return list of (start_time, end_time) tuples for target_date."""
        slots = []
        current = datetime.combine(target_date, self.start_time)
        window_end = datetime.combine(target_date, self.end_time)
        step = timedelta(minutes=self.slot_duration_minutes)
        while current + step <= window_end:
            slots.append((current.time(), (current + step).time()))
            current += step
        return slots
