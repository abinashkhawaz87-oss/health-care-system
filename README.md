# Health Appointment & Patient Record System
### SwasthyaCare Clinic — BIM Bachelor Project (Tribhuvan University, Mechi Multiple Campus)

A lightweight, secure Django web application for outpatient clinics in Nepal (`Asia/Kathmandu`).

- **Authors:** Abinash Bhujel (`7-2-2-272-2023`), Arpita Siwakoti (`7-2-2-289-2023`)
- **Supervisor:** Krishna Pd. Acharya

## Features Implemented
- **Roles & Server-Side Access Control:** Patient (self-register), Doctor (admin-created, sees only Confirmed/Completed patients), Admin (cannot read medical contents).
- **Departments, Doctors & Availability:** Search/filter by department; weekly schedules default to Sunday–Friday working, Saturday off.
- **Appointments & Row Locking:** `Pending → Confirmed → Completed / No-show`, `Cancelled` / `Rejected` rules, 2-hour cutoff for patient reschedule/cancel, transaction + `select_for_update()` to stop double booking.
- **Encrypted Medical Records:** Diagnosis, prescription, and notes encrypted at rest with **Fernet** (`FERNET_KEY` in `.env`).
- **Private Report Files:** PDF/JPG/PNG only, max 5 MB, magic-byte validation, stored outside public URLs and served through permission-checked views.
- **Audit Logging:** Logs record/file views, creations, updates, uploads, downloads, and denied attempts (never stores medical plaintext).
- **Notifications & Reminders:** In-app + email (console backend in dev) + once-only `send_appointment_reminders` command.
- **Analytics & Reports:** Appointments over time, patient visits, demand by department, busiest hours, cancellation rate, CSV export (formula-safe), and print view.

## Quick Start (Local Run)

1. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
2. Environment file (`.env`):
   - Copy `.env.example` to `.env` if not already present.
   - Set `DB_ENGINE=sqlite` for quick local testing, **or** `DB_ENGINE=mysql` with your MySQL 8.4 credentials (`health_clinic_db`).
   - Generate a Fernet key if needed:
     ```powershell
     python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
     ```
3. Run migrations & seed demo data:
   ```powershell
   python manage.py migrate
   python manage.py seed_demo
   ```
4. Start the development server:
   ```powershell
   python manage.py runserver
   ```
5. Open `http://127.0.0.1:8000/`

## Demo Logins (Fake Data Only)
| Role | Email | Password |
| :--- | :--- | :--- |
| **Admin** | `admin@clinic.local` | `AdminPass123!` |
| **Doctor** | `anita.shrestha@clinic.local` | `DoctorPass123!` |
| **Patient** | `sita.sharma@clinic.local` | `PatientPass123!` |

## Useful Commands
- Run automated tests: `python manage.py test`
- Send next-day reminders (idempotent): `python manage.py send_appointment_reminders`
- Re-seed safely: `python manage.py seed_demo`

## Documentation
- [Requirements Specification](docs/requirements.md)
- [System Design & Diagrams](docs/design.md)
"# health-appointment-and-patient-record-system" 
"# health-appointment-and-patient-record-system" 
"# health-appointment-and-patient-record-system" 
