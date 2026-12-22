"""In-app Notification model."""
from django.db import models

from apps.accounts.models import User


class Notification(models.Model):
    class Kind(models.TextChoices):
        BOOKED = "BOOKED", "Appointment Booked"
        CONFIRMED = "CONFIRMED", "Appointment Confirmed"
        REJECTED = "REJECTED", "Appointment Rejected"
        RESCHEDULED = "RESCHEDULED", "Appointment Rescheduled"
        CANCELLED = "CANCELLED", "Appointment Cancelled"
        COMPLETED = "COMPLETED", "Appointment Completed"
        NO_SHOW = "NO_SHOW", "Marked No-show"
        REMINDER = "REMINDER", "Appointment Reminder"
        SYSTEM = "SYSTEM", "System Notice"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=160)
    message = models.TextField()
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.SYSTEM)
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} — {self.title}"
