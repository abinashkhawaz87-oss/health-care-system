"""MedicalRecord (Fernet-encrypted), ReportFile (private storage), and AuditLog models."""
from pathlib import Path
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models

from apps.accounts.models import PatientProfile, User
from apps.appointments.models import Appointment
from apps.doctors.models import DoctorProfile
from config.encryption import decrypt_text, encrypt_text

# Private storage outside STATIC_URL / public serving
private_storage = FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


def report_upload_path(instance, filename):
    ext = Path(filename).suffix.lower()
    return f"reports/{uuid.uuid4().hex}{ext}"


class MedicalRecord(models.Model):
    """Clinical record with Fernet-encrypted diagnosis, prescription, and notes."""

    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name="medical_record")
    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name="medical_records")
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name="medical_records")
    diagnosis_encrypted = models.TextField(blank=True)
    prescription_encrypted = models.TextField(blank=True)
    notes_encrypted = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Record #{self.pk} (Appointment #{self.appointment_id})"

    @property
    def diagnosis(self) -> str:
        return decrypt_text(self.diagnosis_encrypted)

    @diagnosis.setter
    def diagnosis(self, value: str):
        self.diagnosis_encrypted = encrypt_text(value)

    @property
    def prescription(self) -> str:
        return decrypt_text(self.prescription_encrypted)

    @prescription.setter
    def prescription(self, value: str):
        self.prescription_encrypted = encrypt_text(value)

    @property
    def notes(self) -> str:
        return decrypt_text(self.notes_encrypted)

    @notes.setter
    def notes(self, value: str):
        self.notes_encrypted = encrypt_text(value)


class ReportFile(models.Model):
    """Uploaded medical report file (PDF/JPG/PNG, max 5 MB) served only via permission checks."""

    medical_record = models.ForeignKey(MedicalRecord, on_delete=models.CASCADE, related_name="report_files")
    file = models.FileField(storage=private_storage, upload_to=report_upload_path)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="uploaded_reports")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"Report #{self.pk}: {self.original_filename}"


class AuditLog(models.Model):
    """Immutable audit log of medical record and report file views, creations, updates, and downloads.

    Never stores plaintext diagnosis, prescription, or clinical notes.
    """

    class Action(models.TextChoices):
        VIEW = "VIEW", "Viewed"
        CREATE = "CREATE", "Created"
        UPDATE = "UPDATE", "Updated"
        DOWNLOAD = "DOWNLOAD", "Downloaded File"
        UPLOAD = "UPLOAD", "Uploaded File"
        DENIED = "DENIED", "Access Denied"

    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="audit_logs")
    action = models.CharField(max_length=20, choices=Action.choices, db_index=True)
    target_model = models.CharField(max_length=50)
    target_id = models.PositiveIntegerField(null=True, blank=True)
    ip_address = models.CharField(max_length=64, blank=True)
    details = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        actor_label = self.actor.email if self.actor else "System"
        return f"{self.created_at:%Y-%m-%d %H:%M} | {actor_label} | {self.action} {self.target_model}#{self.target_id}"
