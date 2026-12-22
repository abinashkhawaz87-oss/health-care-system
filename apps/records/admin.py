"""Django admin registration — intentionally hides all decrypted medical contents and files."""
from django.contrib import admin

from apps.records.models import AuditLog, MedicalRecord, ReportFile


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    """Admin can only see non-sensitive metadata (no diagnosis, prescription, or notes)."""

    list_display = ("id", "appointment_id", "patient", "doctor", "created_at", "updated_at")
    fields = ("appointment", "patient", "doctor", "created_at", "updated_at")
    readonly_fields = ("appointment", "patient", "doctor", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ReportFile)
class ReportFileAdmin(admin.ModelAdmin):
    """Admin cannot view/download report file contents."""

    list_display = ("id", "medical_record_id", "content_type", "size_bytes", "uploaded_at")
    fields = ("medical_record", "content_type", "size_bytes", "uploaded_by", "uploaded_at")
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "target_model", "target_id", "ip_address")
    list_filter = ("action", "target_model")
    readonly_fields = ("actor", "action", "target_model", "target_id", "ip_address", "details", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
