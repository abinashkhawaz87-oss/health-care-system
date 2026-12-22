"""Permission-checked views for medical records, private report files, and audit logs.

Critical RBAC rules:
- Admin CANNOT read medical record contents or download report files (HTTP 403).
- Doctor can ONLY view/create/update patients with a Confirmed or Completed appointment with them.
- Patient can ONLY view/download their own records and report files.
- Every view, create, update, upload, download, and denied attempt is logged in AuditLog.
"""
from pathlib import Path

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import PatientProfile, User
from apps.appointments.models import Appointment
from apps.doctors.models import DoctorProfile
from apps.records.forms import MedicalRecordForm, ReportFileUploadForm
from apps.records.models import AuditLog, MedicalRecord, ReportFile
from config.security import get_client_ip, role_required

AUTHORIZED_DOC_STATUSES = (Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED)


def _log_audit(request, action: str, target_model: str, target_id=None, details: str = ""):
    AuditLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action,
        target_model=target_model,
        target_id=target_id,
        ip_address=get_client_ip(request),
        details=details[:255],
    )


def _doctor_can_access_patient(doctor: DoctorProfile, patient: PatientProfile) -> bool:
    return Appointment.objects.filter(
        doctor=doctor,
        patient=patient,
        status__in=AUTHORIZED_DOC_STATUSES,
    ).exists()


@role_required(User.Role.PATIENT)
def patient_records_list(request):
    patient, _ = PatientProfile.objects.get_or_create(user=request.user)
    records = (
        MedicalRecord.objects.select_related("appointment", "doctor__user", "doctor__department")
        .prefetch_related("report_files")
        .filter(patient=patient)
        .order_by("-created_at")
    )
    _log_audit(request, AuditLog.Action.VIEW, "MedicalRecord", None, "Listed own medical records")
    return render(request, "records/patient_records.html", {"records": records})


@role_required(User.Role.DOCTOR)
def doctor_patients_list(request):
    doctor = get_object_or_404(DoctorProfile, user=request.user)
    patients = (
        PatientProfile.objects.select_related("user")
        .filter(
            appointments__doctor=doctor,
            appointments__status__in=AUTHORIZED_DOC_STATUSES,
        )
        .distinct()
        .order_by("user__full_name")
    )
    return render(request, "records/doctor_patients.html", {"patients": patients})


@role_required(User.Role.DOCTOR)
def doctor_patient_history(request, patient_id):
    doctor = get_object_or_404(DoctorProfile, user=request.user)
    patient = get_object_or_404(PatientProfile.objects.select_related("user"), pk=patient_id)
    if not _doctor_can_access_patient(doctor, patient):
        _log_audit(
            request,
            AuditLog.Action.DENIED,
            "PatientProfile",
            patient.pk,
            "Doctor attempted to view unauthorized patient history",
        )
        raise PermissionDenied(
            "You can only view patients who have a Confirmed or Completed appointment with you."
        )

    appointments = (
        Appointment.objects.select_related("doctor__user", "doctor__department")
        .filter(patient=patient, doctor=doctor, status__in=AUTHORIZED_DOC_STATUSES)
        .order_by("-appointment_date", "-start_time")
    )
    records = (
        MedicalRecord.objects.select_related("appointment", "doctor__user", "doctor__department")
        .prefetch_related("report_files")
        .filter(patient=patient)
        .order_by("-created_at")
    )
    _log_audit(request, AuditLog.Action.VIEW, "PatientProfile", patient.pk, "Viewed authorized patient history")
    return render(
        request,
        "records/doctor_patient_history.html",
        {"patient": patient, "appointments": appointments, "records": records},
    )


@role_required(User.Role.DOCTOR)
def record_create_or_edit(request, appointment_id):
    doctor = get_object_or_404(DoctorProfile, user=request.user)
    appointment = get_object_or_404(
        Appointment.objects.select_related("patient__user", "doctor__user", "doctor__department"),
        pk=appointment_id,
    )
    if appointment.doctor_id != doctor.id:
        _log_audit(request, AuditLog.Action.DENIED, "Appointment", appointment.pk, "Doctor not assigned")
        raise PermissionDenied("You can only add medical records for your own appointments.")
    if appointment.status not in AUTHORIZED_DOC_STATUSES:
        messages.error(request, "Medical records can only be added for Confirmed or Completed appointments.")
        return redirect("appointments:doctor_list")

    existing = MedicalRecord.objects.filter(appointment=appointment).first()
    if request.method == "POST":
        form = MedicalRecordForm(request.POST)
        if form.is_valid():
            if existing:
                record = existing
                action = AuditLog.Action.UPDATE
                detail = f"Updated record for appointment #{appointment.pk}"
            else:
                record = MedicalRecord(
                    appointment=appointment,
                    patient=appointment.patient,
                    doctor=doctor,
                )
                action = AuditLog.Action.CREATE
                detail = f"Created record for appointment #{appointment.pk}"

            record.diagnosis = form.cleaned_data["diagnosis"]
            record.prescription = form.cleaned_data["prescription"]
            record.notes = form.cleaned_data["notes"]
            record.save()
            _log_audit(request, action, "MedicalRecord", record.pk, detail)
            messages.success(request, "Medical record saved securely (encrypted at rest).")
            return redirect("records:detail", record_id=record.pk)
    else:
        initial = {}
        if existing:
            initial = {
                "diagnosis": existing.diagnosis,
                "prescription": existing.prescription,
                "notes": existing.notes,
            }
        form = MedicalRecordForm(initial=initial)

    return render(
        request,
        "records/record_form.html",
        {"form": form, "appointment": appointment, "existing": existing},
    )


@role_required(User.Role.PATIENT, User.Role.DOCTOR)
def record_detail(request, record_id):
    """View decrypted medical record. Admin is strictly blocked (403)."""
    record = get_object_or_404(
        MedicalRecord.objects.select_related("appointment", "patient__user", "doctor__user", "doctor__department")
        .prefetch_related("report_files"),
        pk=record_id,
    )

    if request.user.role == User.Role.PATIENT:
        if record.patient.user_id != request.user.id:
            _log_audit(request, AuditLog.Action.DENIED, "MedicalRecord", record.pk, "Patient tried viewing another patient's record")
            raise PermissionDenied("You can only view your own medical records.")
    elif request.user.role == User.Role.DOCTOR:
        doctor = get_object_or_404(DoctorProfile, user=request.user)
        if not _doctor_can_access_patient(doctor, record.patient):
            _log_audit(request, AuditLog.Action.DENIED, "MedicalRecord", record.pk, "Doctor not authorized for patient")
            raise PermissionDenied("You do not have permission to view this medical record.")

    _log_audit(request, AuditLog.Action.VIEW, "MedicalRecord", record.pk, f"Viewed record for appointment #{record.appointment_id}")
    upload_form = ReportFileUploadForm() if request.user.role == User.Role.DOCTOR and record.doctor.user_id == request.user.id else None
    return render(
        request,
        "records/record_detail.html",
        {
            "record": record,
            "diagnosis": record.diagnosis,
            "prescription": record.prescription,
            "notes": record.notes,
            "upload_form": upload_form,
            "can_edit": request.user.role == User.Role.DOCTOR and record.doctor.user_id == request.user.id,
        },
    )


@role_required(User.Role.DOCTOR)
def upload_report_file(request, record_id):
    if request.method != "POST":
        return redirect("records:detail", record_id=record_id)
    record = get_object_or_404(MedicalRecord.objects.select_related("doctor"), pk=record_id)
    if record.doctor.user_id != request.user.id:
        _log_audit(request, AuditLog.Action.DENIED, "MedicalRecord", record.pk, "Doctor tried uploading to another doctor's record")
        raise PermissionDenied("Only the attending doctor can upload report files to this record.")

    form = ReportFileUploadForm(request.POST, request.FILES)
    if form.is_valid():
        uploaded = form.cleaned_data["file"]
        report = ReportFile.objects.create(
            medical_record=record,
            file=uploaded,
            original_filename=Path(uploaded.name).name[:255],
            content_type=getattr(uploaded, "detected_content_type", "application/octet-stream"),
            size_bytes=uploaded.size,
            uploaded_by=request.user,
        )
        _log_audit(
            request,
            AuditLog.Action.UPLOAD,
            "ReportFile",
            report.pk,
            f"Uploaded {report.content_type} ({report.size_bytes} bytes) to record #{record.pk}",
        )
        messages.success(request, f"Report file '{report.original_filename}' uploaded securely.")
    else:
        for err_list in form.errors.values():
            for err in err_list:
                messages.error(request, err)
    return redirect("records:detail", record_id=record.pk)


@role_required(User.Role.PATIENT, User.Role.DOCTOR)
def download_report_file(request, report_id):
    """Serve private medical report file only after strict role/object authorization.

    Admin accounts are explicitly denied (HTTP 403).
    """
    report = get_object_or_404(
        ReportFile.objects.select_related("medical_record__patient", "medical_record__doctor"),
        pk=report_id,
    )
    record = report.medical_record

    if request.user.role == User.Role.PATIENT:
        if record.patient.user_id != request.user.id:
            _log_audit(request, AuditLog.Action.DENIED, "ReportFile", report.pk, "Patient tried downloading another patient's file")
            raise PermissionDenied("You can only download your own report files.")
    elif request.user.role == User.Role.DOCTOR:
        doctor = get_object_or_404(DoctorProfile, user=request.user)
        if not _doctor_can_access_patient(doctor, record.patient):
            _log_audit(request, AuditLog.Action.DENIED, "ReportFile", report.pk, "Doctor not authorized for patient file")
            raise PermissionDenied("You do not have permission to download this report file.")

    _log_audit(request, AuditLog.Action.DOWNLOAD, "ReportFile", report.pk, f"Downloaded file for record #{record.pk}")
    response = FileResponse(
        report.file.open("rb"),
        as_attachment=True,
        filename=report.original_filename,
        content_type=report.content_type or "application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response


@role_required(User.Role.ADMIN)
def admin_audit_logs(request):
    """Admin can review audit log metadata only — zero medical plaintext is ever stored."""
    action_filter = request.GET.get("action", "").strip().upper()
    logs = AuditLog.objects.select_related("actor").order_by("-created_at")
    if action_filter in AuditLog.Action.values:
        logs = logs.filter(action=action_filter)
    return render(
        request,
        "records/admin_audit_logs.html",
        {
            "logs": logs[:200],
            "action_filter": action_filter,
            "actions": AuditLog.Action.choices,
        },
    )
