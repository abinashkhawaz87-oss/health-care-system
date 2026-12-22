"""Idempotent management command to populate fake Nepal clinic demo data."""
from datetime import date, time, timedelta
import random

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import PatientProfile, User
from apps.appointments.models import Appointment
from apps.doctors.models import Availability, Department, DoctorProfile
from apps.notifications.models import Notification
from apps.records.models import AuditLog, MedicalRecord


class Command(BaseCommand):
    help = "Create realistic fake demo data for SwasthyaCare Clinic (safe to run multiple times)."

    def handle(self, *args, **options):
        with transaction.atomic():
            # 1. Admin account
            admin_user, created = User.objects.get_or_create(
                email="admin@clinic.local",
                defaults={
                    "full_name": "Prakash Adhikari",
                    "phone": "+977-9801000001",
                    "role": User.Role.ADMIN,
                    "is_staff": True,
                    "is_superuser": True,
                },
            )
            if created:
                admin_user.set_password("AdminPass123!")
                admin_user.save()

            # 2. Departments
            dept_specs = [
                ("General Medicine", "Primary consultations, fever, blood pressure, diabetes, and routine checkups."),
                ("Pediatrics", "Child health, growth monitoring, vaccination guidance, and newborn care."),
                ("Dermatology", "Skin, hair, allergy, and nail consultations with outpatient care."),
                ("Orthopedics", "Bone, joint, sports injury, and back pain evaluation."),
                ("Gynecology", "Women's health, prenatal counseling, and preventive screening."),
            ]
            departments = {}
            for name, desc in dept_specs:
                dept, _ = Department.objects.get_or_create(
                    name=name,
                    defaults={"description": desc, "is_active": True},
                )
                departments[name] = dept

            # 3. Doctors (Sun-Fri working, Saturday off by default)
            doc_specs = [
                ("anita.shrestha@clinic.local", "Dr. Anita Shrestha", "+977-9801000101", "General Medicine", "Internal Medicine", "MBBS, MD", "NMC-14821", 600),
                ("bikram.karki@clinic.local", "Dr. Bikram Karki", "+977-9801000102", "Pediatrics", "Child Health", "MBBS, MD Pediatrics", "NMC-16204", 650),
                ("meena.gurung@clinic.local", "Dr. Meena Gurung", "+977-9801000103", "Dermatology", "Clinical Dermatology", "MBBS, MD Derm", "NMC-17550", 700),
                ("rajesh.thapa@clinic.local", "Dr. Rajesh Thapa", "+977-9801000104", "Orthopedics", "Orthopedic Surgery", "MBBS, MS Ortho", "NMC-18912", 750),
                ("sunita.poudel@clinic.local", "Dr. Sunita Poudel", "+977-9801000105", "Gynecology", "Obstetrics & Gynecology", "MBBS, MD OBG", "NMC-19344", 700),
            ]
            doctors = []
            for email, full_name, phone, dept_name, spec, qual, nmc, fee in doc_specs:
                u, u_created = User.objects.get_or_create(
                    email=email,
                    defaults={"full_name": full_name, "phone": phone, "role": User.Role.DOCTOR},
                )
                if u_created:
                    u.set_password("DoctorPass123!")
                    u.save()
                doc, _ = DoctorProfile.objects.get_or_create(
                    user=u,
                    defaults={
                        "department": departments[dept_name],
                        "specialization": spec,
                        "qualification": qual,
                        "nmc_number": nmc,
                        "consultation_fee": fee,
                        "bio": f"Experienced consultant in {spec.lower()} serving families across Jhapa and eastern Nepal.",
                        "is_active": True,
                    },
                )
                if not doc.availabilities.exists():
                    # Sunday (6) through Friday (4); Saturday (5) intentionally off!
                    for day in [6, 0, 1, 2, 3, 4]:
                        Availability.objects.create(
                            doctor=doc,
                            day_of_week=day,
                            start_time=time(9, 0),
                            end_time=time(13, 0),
                            slot_duration_minutes=30,
                            is_active=True,
                        )
                        Availability.objects.create(
                            doctor=doc,
                            day_of_week=day,
                            start_time=time(14, 0),
                            end_time=time(17, 0),
                            slot_duration_minutes=30,
                            is_active=True,
                        )
                doctors.append(doc)

            # 4. Patients
            patient_specs = [
                ("sita.sharma@clinic.local", "Sita Sharma", "+977-9841000201", date(1996, 4, 12), "FEMALE", "O+", "Bhadrapur-8, Jhapa"),
                ("ramesh.nepal@clinic.local", "Ramesh Nepal", "+977-9841000202", date(1988, 11, 5), "MALE", "B+", "Birtamode-4, Jhapa"),
                ("dipika.rai@clinic.local", "Dipika Rai", "+977-9841000203", date(2001, 2, 20), "FEMALE", "A+", "Damak-6, Jhapa"),
                ("kiran.basnet@clinic.local", "Kiran Basnet", "+977-9841000204", date(1979, 8, 14), "MALE", "AB+", "Mechinagar-10, Jhapa"),
                ("puja.tamang@clinic.local", "Puja Tamang", "+977-9841000205", date(1994, 7, 30), "FEMALE", "O-", "Kankai-3, Jhapa"),
                ("bibek.limbu@clinic.local", "Bibek Limbu", "+977-9841000206", date(1991, 1, 9), "MALE", "A-", "Arjundhara-5, Jhapa"),
            ]
            patients = []
            for email, full_name, phone, dob, gender, bg, address in patient_specs:
                u, u_created = User.objects.get_or_create(
                    email=email,
                    defaults={"full_name": full_name, "phone": phone, "role": User.Role.PATIENT},
                )
                if u_created:
                    u.set_password("PatientPass123!")
                    u.save()
                p, _ = PatientProfile.objects.get_or_create(
                    user=u,
                    defaults={
                        "date_of_birth": dob,
                        "gender": gender,
                        "blood_group": bg,
                        "address": address,
                        "emergency_contact_name": "Family Contact (Demo)",
                        "emergency_contact_phone": "+977-9800000000",
                    },
                )
                patients.append(p)

            # 5. Seed appointments only if none exist yet (keeps repeated runs idempotent)
            if not Appointment.objects.exists():
                today = timezone.localdate()
                rng = random.Random(42)
                slot_hours = [
                    (time(9, 0), time(9, 30)),
                    (time(9, 30), time(10, 0)),
                    (time(10, 0), time(10, 30)),
                    (time(10, 30), time(11, 0)),
                    (time(11, 0), time(11, 30)),
                    (time(14, 0), time(14, 30)),
                    (time(15, 0), time(15, 30)),
                    (time(16, 0), time(16, 30)),
                ]
                reasons = [
                    "Routine health checkup",
                    "Persistent cough and mild fever",
                    "Follow-up blood pressure review",
                    "Skin rash consultation",
                    "Knee pain after walking",
                    "Child fever and cold",
                    "Migraine and dizziness",
                ]
                used_slots = set()
                sample_diagnoses = [
                    ("Viral upper respiratory infection", "Paracetamol 500mg TDS for 3 days; warm fluids; rest.", "Follow up in 5 days if fever persists."),
                    ("Essential hypertension (Stage 1)", "Amlodipine 5mg OD morning; low-salt diet.", "Monitor BP twice weekly and bring log."),
                    ("Allergic contact dermatitis", "Cetirizine 10mg HS for 5 days; mild steroid cream BD.", "Avoid harsh soaps on affected area."),
                    ("Mechanical lower back strain", "Ibuprofen 400mg BD after meals for 4 days; gentle stretching.", "Return if numbness or radiating pain occurs."),
                ]

                # Past 28 days of realistic clinic activity (skip Saturdays)
                created_completed = []
                for days_ago in range(28, 0, -1):
                    appt_date = today - timedelta(days=days_ago)
                    if appt_date.weekday() == 5:  # Saturday off
                        continue
                    count_today = rng.randint(1, 3)
                    for _ in range(count_today):
                        doc = rng.choice(doctors)
                        pat = rng.choice(patients)
                        st, et = rng.choice(slot_hours)
                        key = (doc.pk, appt_date, st)
                        if key in used_slots:
                            continue
                        used_slots.add(key)
                        status = rng.choices(
                            [
                                Appointment.Status.COMPLETED,
                                Appointment.Status.CANCELLED,
                                Appointment.Status.NO_SHOW,
                                Appointment.Status.REJECTED,
                            ],
                            weights=[68, 16, 10, 6],
                        )[0]
                        appt = Appointment.objects.create(
                            patient=pat,
                            doctor=doc,
                            appointment_date=appt_date,
                            start_time=st,
                            end_time=et,
                            status=status,
                            reason=rng.choice(reasons),
                        )
                        if status == Appointment.Status.COMPLETED:
                            created_completed.append(appt)

                # Create encrypted medical records for several completed visits
                for idx, appt in enumerate(created_completed[:12]):
                    diag, rx, note = sample_diagnoses[idx % len(sample_diagnoses)]
                    rec = MedicalRecord(appointment=appt, patient=appt.patient, doctor=appt.doctor)
                    rec.diagnosis = f"{diag} (demo record #{idx + 1})"
                    rec.prescription = rx
                    rec.notes = note
                    rec.save()
                    AuditLog.objects.create(
                        actor=appt.doctor.user,
                        action=AuditLog.Action.CREATE,
                        target_model="MedicalRecord",
                        target_id=rec.pk,
                        ip_address="127.0.0.1",
                        details=f"Seeded demo record for appointment #{appt.pk}",
                    )

                # Ensure tomorrow (if Saturday, pick Sunday) has confirmed appointments to demo reminder command
                tomorrow = today + timedelta(days=1)
                upcoming_day = tomorrow + timedelta(days=1) if tomorrow.weekday() == 5 else tomorrow
                future_pairs = [
                    (patients[0], doctors[0], upcoming_day, time(10, 0), time(10, 30), Appointment.Status.CONFIRMED, "Annual blood pressure review"),
                    (patients[1], doctors[1], upcoming_day, time(11, 0), time(11, 30), Appointment.Status.CONFIRMED, "Pediatric follow-up"),
                    (patients[2], doctors[2], upcoming_day, time(14, 0), time(14, 30), Appointment.Status.PENDING, "Allergy rash check"),
                    (patients[0], doctors[3], upcoming_day + timedelta(days=2 if (upcoming_day + timedelta(days=1)).weekday() == 5 else 1), time(9, 30), time(10, 0), Appointment.Status.PENDING, "Shoulder stiffness"),
                ]
                for pat, doc, d, st, et, status, reason in future_pairs:
                    if d.weekday() == 5:
                        d = d + timedelta(days=1)
                    Appointment.objects.create(
                        patient=pat,
                        doctor=doc,
                        appointment_date=d,
                        start_time=st,
                        end_time=et,
                        status=status,
                        reason=reason,
                    )

                # Sample in-app notifications
                Notification.objects.create(
                    user=patients[0].user,
                    title="Welcome to SwasthyaCare Clinic",
                    message="You can browse doctors by department, book appointments, and view your encrypted medical records anytime.",
                    kind=Notification.Kind.SYSTEM,
                    link="/doctors/",
                )
                Notification.objects.create(
                    user=doctors[0].user,
                    title="Pending Appointment Review",
                    message="You have upcoming appointments awaiting confirmation on your doctor dashboard.",
                    kind=Notification.Kind.BOOKED,
                    link="/appointments/doctor/",
                )

        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully!"))
        self.stdout.write("Demo logins:")
        self.stdout.write("  Admin   : admin@clinic.local / AdminPass123!")
        self.stdout.write("  Doctor  : anita.shrestha@clinic.local / DoctorPass123!")
        self.stdout.write("  Patient : sita.sharma@clinic.local / PatientPass123!")
