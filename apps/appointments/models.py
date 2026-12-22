"""Appointment model with strict status lifecycle and slot-holding rules."""
from datetime import datetime, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.accounts.models import PatientProfile
from apps.doctors.models import DoctorProfile


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        COMPLETED = "COMPLETED", "Completed"
        NO_SHOW = "NO_SHOW", "No-show"
        CANCELLED = "CANCELLED", "Cancelled"
        REJECTED = "REJECTED", "Rejected"

    ACTIVE_SLOT_STATUSES = (Status.PENDING, Status.CONFIRMED)
    TERMINAL_STATUSES = (Status.COMPLETED, Status.NO_SHOW, Status.CANCELLED, Status.REJECTED)

    ALLOWED_TRANSITIONS = {
        Status.PENDING: {Status.CONFIRMED, Status.REJECTED, Status.CANCELLED},
        Status.CONFIRMED: {Status.COMPLETED, Status.NO_SHOW, Status.CANCELLED},
        Status.COMPLETED: set(),
        Status.NO_SHOW: set(),
        Status.CANCELLED: set(),
        Status.REJECTED: set(),
    }

    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name="appointments")
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name="appointments")
    appointment_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    reason = models.CharField(max_length=255, blank=True)
    staff_note = models.CharField(max_length=255, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-appointment_date", "-start_time"]
        indexes = [
            models.Index(fields=["doctor", "appointment_date", "start_time", "status"]),
            models.Index(fields=["patient", "appointment_date"]),
        ]

    def __str__(self):
        return (
            f"#{self.pk} | {self.patient.user.full_name} → {self.doctor.user.full_name} "
            f"on {self.appointment_date} {self.start_time.strftime('%H:%M')} ({self.get_status_display()})"
        )

    @property
    def scheduled_datetime(self):
        """Return timezone-aware datetime in Asia/Kathmandu."""
        tz = timezone.get_current_timezone()
        naive = datetime.combine(self.appointment_date, self.start_time)
        return timezone.make_aware(naive, tz)

    @property
    def can_patient_modify(self) -> bool:
        """True if patient may reschedule or cancel (>= MIN_CHANGE_HOURS_BEFORE ahead)."""
        if self.status not in self.ACTIVE_SLOT_STATUSES:
            return False
        cutoff = self.scheduled_datetime - timedelta(hours=settings.MIN_CHANGE_HOURS_BEFORE)
        return timezone.now() <= cutoff

    @property
    def holds_slot(self) -> bool:
        return self.status in self.ACTIVE_SLOT_STATUSES

    def can_transition_to(self, new_status: str) -> bool:
        return new_status in self.ALLOWED_TRANSITIONS.get(self.status, set())
