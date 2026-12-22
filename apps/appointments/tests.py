"""Comprehensive unit and integration tests linked to requirement IDs."""
from datetime import date, datetime, time, timedelta
import shutil
import tempfile

from django.core import mail
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import PatientProfile, User
from apps.analytics.services import safe_csv_cell
from apps.appointments.models import Appointment
from apps.appointments.services import (
    book_appointment,
    change_appointment_status,
    reschedule_appointment,
)
from apps.doctors.models import Availability, Department, DoctorProfile
from apps.notifications.models import Notification
from apps.records.models import AuditLog, MedicalRecord, ReportFile


def next_working_day(offset_days=1):
    """Return a future date that is NOT Saturday (weekday 5)."""
    d = timezone.localdate() + timedelta(days=offset_days)
    while d.weekday() == 5:
        d += timedelta(days=1)
    return d


def next_saturday():
    d = timezone.localdate() + timedelta(days=1)
    while d.weekday() != 5:
        d += timedelta(days=1)
    return d


TEMP_PRIVATE_MEDIA = tempfile.mkdtemp(prefix="clinic_test_media_")


@override_settings(
    PRIVATE_MEDIA_ROOT=TEMP_PRIVATE_MEDIA,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class ClinicSystemTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_PRIVATE_MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.dept = Department.objects.create(name="General Medicine", description="Primary care")
        self.admin = User.objects.create_user(
            email="admin@test.local", full_name="Admin User", password="Password123!", role=User.Role.ADMIN
        )
        self.doc_user = User.objects.create_user(
            email="doc1@test.local", full_name="Dr. One", password="Password123!", role=User.Role.DOCTOR
        )
        self.doc2_user = User.objects.create_user(
            email="doc2@test.local", full_name="Dr. Two", password="Password123!", role=User.Role.DOCTOR
        )
        self.doctor = DoctorProfile.objects.create(
            user=self.doc_user,
            department=self.dept,
            specialization="Internal Medicine",
            qualification="MBBS, MD",
            consultation_fee=500,
        )
        self.doctor2 = DoctorProfile.objects.create(
            user=self.doc2_user,
            department=self.dept,
            specialization="Cardiology",
            qualification="MBBS, MD",
            consultation_fee=700,
        )
        # Default Sun-Fri schedule, Saturday off
        for day in [6, 0, 1, 2, 3, 4]:
            Availability.objects.create(
                doctor=self.doctor,
                day_of_week=day,
                start_time=time(9, 0),
                end_time=time(13, 0),
                slot_duration_minutes=30,
            )
            Availability.objects.create(
                doctor=self.doctor2,
                day_of_week=day,
                start_time=time(9, 0),
                end_time=time(13, 0),
                slot_duration_minutes=30,
            )

        self.pat1_user = User.objects.create_user(
            email="pat1@test.local", full_name="Patient One", password="Password123!", role=User.Role.PATIENT
        )
        self.pat2_user = User.objects.create_user(
            email="pat2@test.local", full_name="Patient Two", password="Password123!", role=User.Role.PATIENT
        )
        self.pat1 = PatientProfile.objects.create(user=self.pat1_user)
        self.pat2 = PatientProfile.objects.create(user=self.pat2_user)
        self.client = Client()

    # FR-ACC-02: Only patients can self-register
    def test_self_registration_forces_patient_role(self):
        resp = self.client.post(
            reverse("accounts:register"),
            {
                "full_name": "New Patient",
                "email": "newpat@test.local",
                "phone": "+977-9800001111",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
                "role": "ADMIN",  # attempted spoofing
            },
        )
        self.assertEqual(resp.status_code, 302)
        u = User.objects.get(email="newpat@test.local")
        self.assertEqual(u.role, User.Role.PATIENT)
        self.assertFalse(u.is_staff)
        self.assertTrue(PatientProfile.objects.filter(user=u).exists())

    # FR-ACC-03: Admin creates doctor account with Sun-Fri default (Sat off)
    def test_admin_creates_doctor_with_saturday_off(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("accounts:admin_create_doctor"),
            {
                "full_name": "Dr. Three",
                "email": "doc3@test.local",
                "phone": "+977-9800002222",
                "department": self.dept.pk,
                "specialization": "Family Medicine",
                "qualification": "MBBS",
                "nmc_number": "NMC-9999",
                "consultation_fee": "600.00",
                "bio": "Test bio",
                "password": "DoctorPassword123!",
            },
        )
        self.assertEqual(resp.status_code, 302)
        doc_u = User.objects.get(email="doc3@test.local")
        self.assertEqual(doc_u.role, User.Role.DOCTOR)
        days = set(doc_u.doctor_profile.availabilities.values_list("day_of_week", flat=True))
        self.assertNotIn(5, days)  # Saturday off
        self.assertEqual(days, {6, 0, 1, 2, 3, 4})

    # FR-ACC-07: Login attempt limiting
    def test_login_attempt_lockout(self):
        for _ in range(5):
            self.client.post(
                reverse("accounts:login"),
                {"email": "pat1@test.local", "password": "WrongPassword!"},
            )
        resp = self.client.post(
            reverse("accounts:login"),
            {"email": "pat1@test.local", "password": "Password123!"},
        )
        self.assertEqual(resp.status_code, 429)

    # FR-DOC-07: Prevent overlapping availability windows
    def test_overlapping_availability_rejected(self):
        with self.assertRaises(ValidationError):
            Availability.objects.create(
                doctor=self.doctor,
                day_of_week=0,  # Monday already has 09:00-13:00
                start_time=time(12, 0),
                end_time=time(15, 0),
                slot_duration_minutes=30,
            )

    # FR-APT-02 & FR-APT-03: No past booking or Saturday/outside-schedule booking
    def test_no_past_or_saturday_booking(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        with self.assertRaises(ValidationError):
            book_appointment(self.pat1, self.doctor, yesterday, time(10, 0))

        sat = next_saturday()
        with self.assertRaises(ValidationError):
            book_appointment(self.pat1, self.doctor, sat, time(10, 0))

        work_day = next_working_day(2)
        with self.assertRaises(ValidationError):
            book_appointment(self.pat1, self.doctor, work_day, time(18, 0))

    # FR-APT-04 & FR-APT-05: Double booking prevention & slot release after cancel/reject
    def test_double_booking_prevented_and_cancel_frees_slot(self):
        d = next_working_day(2)
        appt = book_appointment(self.pat1, self.doctor, d, time(10, 0))
        with self.assertRaises(ValidationError):
            book_appointment(self.pat2, self.doctor, d, time(10, 0))

        # Cancelling frees the slot so another patient can book it
        change_appointment_status(appt, Appointment.Status.CANCELLED, self.pat1_user)
        appt2 = book_appointment(self.pat2, self.doctor, d, time(10, 0))
        self.assertEqual(appt2.status, Appointment.Status.PENDING)

    # FR-APT-06 & FR-APT-08: 2-hour cutoff & reschedule resets to Pending + clears reminder
    def test_reschedule_resets_to_pending_and_enforces_2h_cutoff(self):
        d1 = next_working_day(2)
        d2 = next_working_day(4)
        appt = book_appointment(self.pat1, self.doctor, d1, time(10, 0))
        change_appointment_status(appt, Appointment.Status.CONFIRMED, self.doc_user)
        appt.reminder_sent_at = timezone.now()
        appt.save(update_fields=["reminder_sent_at"])

        updated = reschedule_appointment(appt, d2, time(11, 0), self.pat1_user)
        self.assertEqual(updated.status, Appointment.Status.PENDING)
        self.assertIsNone(updated.reminder_sent_at)

        # Force appointment start to 30 minutes from now to verify 2-hour cutoff
        soon = timezone.localtime(timezone.now() + timedelta(minutes=30))
        appt_soon = Appointment.objects.create(
            patient=self.pat2,
            doctor=self.doctor,
            appointment_date=soon.date(),
            start_time=soon.time().replace(second=0, microsecond=0),
            end_time=(soon + timedelta(minutes=30)).time().replace(second=0, microsecond=0),
            status=Appointment.Status.CONFIRMED,
        )
        with self.assertRaises(ValidationError):
            change_appointment_status(appt_soon, Appointment.Status.CANCELLED, self.pat2_user)
        with self.assertRaises(ValidationError):
            reschedule_appointment(appt_soon, d2, time(9, 30), self.pat2_user)

    # FR-APT-11: Strict state machine transitions
    def test_invalid_status_transitions_blocked(self):
        d = next_working_day(2)
        appt = book_appointment(self.pat1, self.doctor, d, time(9, 30))
        # Cannot jump directly from Pending to Completed
        with self.assertRaises(ValidationError):
            change_appointment_status(appt, Appointment.Status.COMPLETED, self.doc_user)
        # Confirm -> Complete -> cannot go back to Confirmed
        change_appointment_status(appt, Appointment.Status.CONFIRMED, self.doc_user)
        change_appointment_status(appt, Appointment.Status.COMPLETED, self.doc_user)
        with self.assertRaises(ValidationError):
            change_appointment_status(appt, Appointment.Status.CONFIRMED, self.doc_user)

    # FR-REC-04, FR-REC-01, FR-REC-06, FR-REC-08, FR-REC-09: Encryption, RBAC, Admin 403, AuditLog
    def test_encrypted_record_rbac_and_audit_log(self):
        d = next_working_day(2)
        appt = book_appointment(self.pat1, self.doctor, d, time(10, 30))
        change_appointment_status(appt, Appointment.Status.CONFIRMED, self.doc_user)

        self.client.force_login(self.doc_user)
        secret_diag = "Acute tonsillitis secret phrase"
        resp = self.client.post(
            reverse("records:create_or_edit", args=[appt.pk]),
            {"diagnosis": secret_diag, "prescription": "Amoxicillin 500mg", "notes": "Rest 5 days"},
        )
        self.assertEqual(resp.status_code, 302)

        record = MedicalRecord.objects.get(appointment=appt)
        # Raw DB column must NOT contain plaintext
        raw = MedicalRecord.objects.filter(pk=record.pk).values_list("diagnosis_encrypted", flat=True).get()
        self.assertNotIn(secret_diag, raw)
        self.assertTrue(raw.startswith("gAAAAA"))
        self.assertEqual(record.diagnosis, secret_diag)

        # Audit log must exist and must NOT contain plaintext diagnosis
        log = AuditLog.objects.filter(target_model="MedicalRecord", target_id=record.pk, action=AuditLog.Action.CREATE).first()
        self.assertIsNotNone(log)
        self.assertNotIn(secret_diag, log.details)

        # Valid PDF upload
        pdf_file = SimpleUploadedFile("lab_report.pdf", b"%PDF-1.4\n%test\n", content_type="application/pdf")
        self.client.post(reverse("records:upload_file", args=[record.pk]), {"file": pdf_file})
        self.assertEqual(record.report_files.count(), 1)
        rf = record.report_files.first()

        # Fake disguised PDF must be rejected
        fake_pdf = SimpleUploadedFile("evil.pdf", b"MZ-not-a-pdf", content_type="application/pdf")
        self.client.post(reverse("records:upload_file", args=[record.pk]), {"file": fake_pdf})
        self.assertEqual(record.report_files.count(), 1)

        # Admin is strictly blocked (403) from reading medical record or downloading report file
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("records:detail", args=[record.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("records:download_file", args=[rf.pk])).status_code, 403)

        # Unrelated Doctor 2 (no Confirmed/Completed appt with pat1) gets 403
        self.client.force_login(self.doc2_user)
        self.assertEqual(self.client.get(reverse("records:doctor_patient_history", args=[self.pat1.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("records:detail", args=[record.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("records:download_file", args=[rf.pk])).status_code, 403)

        # Patient 2 gets 403 trying to read Patient 1's record or file
        self.client.force_login(self.pat2_user)
        self.assertEqual(self.client.get(reverse("records:detail", args=[record.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("records:download_file", args=[rf.pk])).status_code, 403)

        # Owning Patient 1 succeeds and nosniff header is set
        self.client.force_login(self.pat1_user)
        self.assertEqual(self.client.get(reverse("records:detail", args=[record.pk])).status_code, 200)
        dl = self.client.get(reverse("records:download_file", args=[rf.pk]))
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl["X-Content-Type-Options"], "nosniff")
        dl.close()

    # FR-NOT-04 & FR-NOT-05: Next-day reminder command sends exactly once
    def test_reminder_command_sends_only_once(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        appt = Appointment.objects.create(
            patient=self.pat1,
            doctor=self.doctor,
            appointment_date=tomorrow,
            start_time=time(10, 0),
            end_time=time(10, 30),
            status=Appointment.Status.CONFIRMED,
        )
        mail.outbox.clear()
        Notification.objects.all().delete()

        call_command("send_appointment_reminders")
        appt.refresh_from_db()
        self.assertIsNotNone(appt.reminder_sent_at)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Notification.objects.filter(user=self.pat1_user, kind=Notification.Kind.REMINDER).count(), 1)

        # Run a second time — must NOT send duplicate email or notification
        call_command("send_appointment_reminders")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Notification.objects.filter(user=self.pat1_user, kind=Notification.Kind.REMINDER).count(), 1)

    # FR-ANA-01 & FR-ANA-07: Analytics access & CSV formula neutralization
    def test_analytics_admin_only_and_csv_export(self):
        self.assertEqual(safe_csv_cell("=SUM(A1:A2)"), "'=SUM(A1:A2)")

        self.client.force_login(self.pat1_user)
        self.assertEqual(self.client.get(reverse("analytics:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("analytics:export_csv")).status_code, 403)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("analytics:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("analytics:print_report")).status_code, 200)
        csv_resp = self.client.get(reverse("analytics:export_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp["Content-Type"])

    # Public pages smoke test
    def test_public_and_dashboard_pages_load(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("doctors:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("doctors:detail", args=[self.doctor.pk])).status_code, 200)

        self.client.force_login(self.pat1_user)
        self.assertEqual(self.client.get(reverse("appointments:patient_dashboard")).status_code, 200)
        self.client.force_login(self.doc_user)
        self.assertEqual(self.client.get(reverse("appointments:doctor_dashboard")).status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("appointments:admin_dashboard")).status_code, 200)
