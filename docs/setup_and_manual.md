# Setup Guide, User Manual & Technical Documentation

## 1. Setup Guide

### Option A: Quick Local Demo (SQLite — Already Configured)
The project `.env` is currently configured with `DB_ENGINE=sqlite` so you can run it immediately without configuring a database server.

```powershell
cd "c:\Users\LOQ\OneDrive\Desktop\project college"
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```
Open `http://127.0.0.1:8000/`.

### Option B: MySQL 8.4 Setup (Production / College Viva Demo)
1. Start MySQL 8.4 (or MariaDB/XAMPP MySQL) and create the database:
   ```sql
   CREATE DATABASE health_clinic_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
2. Update `.env`:
   ```env
   DB_ENGINE=mysql
   DB_NAME=health_clinic_db
   DB_USER=root
   DB_PASSWORD=your-password
   DB_HOST=127.0.0.1
   DB_PORT=3306
   ```
3. Run migrations and seed demo data:
   ```powershell
   python manage.py migrate
   python manage.py seed_demo
   python manage.py runserver
   ```
*(The project uses `PyMySQL` automatically when `DB_ENGINE=mysql`, so no C compiler is required on Windows.)*

### Generating a New Secret / Fernet Key
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
> **Important:** Do **not** lose or replace `FERNET_KEY` after real/demo records are saved, otherwise existing encrypted text cannot be decrypted.

---

## 2. User Manual

### Patient
1. Register via **Patient Sign Up** (`/accounts/register/`).
2. Browse specialists on **Find Doctors** and filter by department.
3. Click **Book Appointment**, pick a future working date (Saturday is off by default), select a time slot, and submit.
4. Manage visits on **My Appointments** — reschedule (returns to `Pending`) or cancel up to **2 hours before** the visit.
5. View decrypted diagnoses, prescriptions, and download lab reports on **My Records**.
6. Check alerts and next-day reminders on **Notifications**.

### Doctor
1. Log in using the account created by the Admin.
2. Open **My Schedule** to add, disable, or remove weekly working hours and slot durations.
3. Open **Appointments** to **Confirm** or **Reject** `Pending` requests, and mark `Confirmed` visits as **Completed** or **No-show**.
4. Open **My Patients** (only lists patients with a `Confirmed` or `Completed` appointment with you) or click **Add/Edit Record** on an appointment to enter encrypted diagnosis, prescription, notes, and upload PDF/JPG/PNG files (max 5 MB).

### Admin
1. Log in to the **Admin Dashboard**.
2. Manage users and create Doctor accounts under **Users** → **+ Create Doctor Account**.
3. Create/edit departments under **Departments** and adjust doctor assignments/schedules under **Doctors**.
4. Filter and manage clinic appointments under **Appointments**.
5. Open **Analytics** to inspect appointments over time, patient visits, demand by department, busiest hours, and cancellation rate; download CSV or open **Print View**.
6. Inspect **Audit Log** for non-sensitive access tracking (who viewed/changed/downloaded what and when).
7. **Privacy enforcement:** Admin receives **403 Forbidden** on all medical record content and report download URLs.

---

## 3. Automated Test Traceability (`apps/appointments/tests.py`)

| Test Method | Linked Requirements | What It Verifies |
| :--- | :--- | :--- |
| `test_self_registration_forces_patient_role` | `FR-ACC-02` | Blocks role spoofing on public registration |
| `test_admin_creates_doctor_with_saturday_off` | `FR-ACC-03`, `FR-DOC-06` | Admin creates doctor with Sun–Fri schedule (Sat off) |
| `test_login_attempt_lockout` | `FR-ACC-07`, `NFR-SEC-07` | Locks login after 5 failed attempts (HTTP 429) |
| `test_overlapping_availability_rejected` | `FR-DOC-07` | Rejects overlapping active availability windows |
| `test_no_past_or_saturday_booking` | `FR-APT-02`, `FR-APT-03` | Rejects past, Saturday, and out-of-schedule slots |
| `test_double_booking_prevented_and_cancel_frees_slot` | `FR-APT-04`, `FR-APT-05` | Blocks duplicate slot booking; cancel frees slot |
| `test_reschedule_resets_to_pending_and_enforces_2h_cutoff` | `FR-APT-06`, `FR-APT-08`, `FR-NOT-05` | Returns to Pending, clears reminder flag, enforces 2h cutoff |
| `test_invalid_status_transitions_blocked` | `FR-APT-11` | Blocks illegal state machine jumps |
| `test_encrypted_record_rbac_and_audit_log` | `FR-REC-01`..`09`, `NFR-SEC-05`..`06` | Fernet ciphertext check, PDF magic-byte validation, Admin 403, unrelated doctor/patient 403, `nosniff`, audit log without plaintext |
| `test_reminder_command_sends_only_once` | `FR-NOT-04`, `FR-NOT-05` | Running reminder command twice sends only 1 email & 1 notification |
| `test_analytics_admin_only_and_csv_export` | `FR-ANA-01`..`07` | Admin-only access, print view, CSV export, formula-injection escaping |
| `test_public_and_dashboard_pages_load` | `FR-APT-13`, `FR-DOC-03`..`04` | All public pages and 3 role dashboards render HTTP 200 |

---

## 4. Simple Viva Explanation Guide
- **Why custom `User` model?** So users log in with email instead of username and every user has an explicit `role` (`PATIENT`, `DOCTOR`, `ADMIN`).
- **How do you prevent double booking in MySQL?** Inside `transaction.atomic()`, we lock the doctor's row with `DoctorProfile.objects.select_for_update()`. Two simultaneous requests wait in line; the second sees the first booking and gets a friendly error.
- **Why Fernet encryption?** Even if someone copies the raw database file, `diagnosis_encrypted`, `prescription_encrypted`, and `notes_encrypted` only show encrypted tokens (`gAAAAA...`), not readable medical text.
- **Why `private_media/`?** Storing lab PDFs outside `static/` ensures nobody can guess a file URL — every download passes through Django permission checks and sets `X-Content-Type-Options: nosniff`.
- **Why no React/Bootstrap CDN?** Smaller page sizes, zero external network dependencies, faster loading on slower clinic internet connections in Nepal, and simpler code to maintain and defend.
