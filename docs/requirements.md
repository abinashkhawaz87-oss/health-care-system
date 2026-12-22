# Software Requirements Specification (SRS)
## Health Appointment & Patient Record System

---

## 1. Document Information & Project Context

| Field | Details |
| :--- | :--- |
| **Project Title** | Health Appointment & Patient Record System *(see note in Section 1.3)* |
| **Institution** | Tribhuvan University, Faculty of Management, Mechi Multiple Campus |
| **Program** | Bachelor in Information Management (BIM) |
| **Submitted By** | Abinash Bhujel (TU Reg. No: `7-2-2-272-2023`), Arpita Siwakoti (TU Reg. No: `7-2-2-289-2023`) |
| **Supervisor** | Krishna Pd. Acharya |
| **Development Methodology** | Waterfall Model (Requirements → Design → Implementation → Testing → Documentation) |
| **Target Context** | Outpatient clinics in Nepal (`Asia/Kathmandu` time zone) |
| **Phase** | Phase 1 — Requirements Specification |
| **Status** | Draft — Awaiting Approval |

### 1.1 Purpose
This document defines the numbered functional and non-functional requirements for the **Health Appointment & Patient Record System**, a lightweight, secure, web-based application tailored for clinics in Nepal. Every design artifact (Phase 2), software module (Phase 3), and test case (Phase 4) traces back to the requirement IDs in this document.

### 1.2 Problem Summary & Objectives
As outlined in the project proposal, many clinics in Nepal still rely on paper registers and manual scheduling, causing long waiting times, booking errors, misplaced records, weak privacy, and limited management visibility. The project addresses these issues by:
1. Modernizing clinic scheduling and reducing reliance on paper-based workflows.
2. Protecting sensitive patient information through role-based access control (RBAC), encryption, and audit logging.
3. Giving doctors fast, authorized access to patient history and appointment lists.
4. Providing administrators with operational analytics and exportable reports without exposing confidential medical contents.

### 1.3 Reconciliation: Proposal vs. Project Specification
Where the project specification is more detailed than `proposal.pdf`, the specification governs. Minor differences are recorded below for clarity during documentation and viva defense:

| Topic | Proposal (`proposal.pdf`) | Detailed Specification | Resolution |
| :--- | :--- | :--- | :--- |
| **Project Title** | Cover page & Gantt chart use *"Patient Report System"*; body text & Figure 2 use *"Patient Record System"*. | *"Health Appointment & Patient Record System"*. | Use **Health Appointment & Patient Record System** throughout (confirm cover page title for final report). |
| **User Roles & Privacy** | Mentions "healthcare staff" accessing records and Admin "Overseeing System". | Strictly 3 roles: **Patient**, **Doctor**, **Admin**. Admin **cannot** read medical contents; Doctor sees **only** patients with a Confirmed or Completed appointment with them. | Enforce stricter RBAC rules as the concrete realization of the proposal's security requirement. |
| **Diagram Placement** | Lists Use Case & DFD under Requirements Analysis table. | Places Use Case, DFD (Level 0 & 1), ER, Class diagram, Schema, and Wireframes in Phase 2 (`docs/design.md`). | Follow detailed Waterfall phases: Phase 1 = `docs/requirements.md`; Phase 2 = `docs/design.md`. |
| **Availability (Unstable Internet)** | Mentions remaining accessible even with unstable internet connections. | Lightweight local HTML/CSS/vanilla JS assets, no heavy frontend frameworks, server-side rendering. | Achieve low-bandwidth resilience via small page payloads and clear retry/error messages. Full offline sync is out of scope. |
| **Deployment** | Mentions test environment deployment and staff training. | Setup guide, user manual, and technical documentation in Phase 5. | Deliver runnable local setup, seed demo data, and comprehensive guides. |

---

## 2. Stakeholders, Roles & Access Matrix

Only **Patients** may self-register. **Admin** creates Doctor accounts. Every page, action, form submission, and file download is checked on the server.

| Capability | Guest | Patient | Doctor | Admin |
| :--- | :---: | :---: | :---: | :---: |
| Self-register as Patient | Yes | No | No | No |
| Log in / Log out / Reset password | Yes (login/reset) | Yes | Yes | Yes |
| Edit own profile | No | Yes | Yes | Yes (basic account) |
| Browse doctors & departments | Yes (or logged-in) | Yes | Yes | Yes |
| Configure working days & time slots | No | No | Own only | Yes (manage) |
| Book an appointment | No | Yes | No | No |
| Reschedule / Cancel appointment | No | Own (≥ 2 hrs before) | Reject/No-show/Complete | Cancel / manage status |
| Confirm / Reject / Complete / No-show | No | No | Assigned only | Manage status (no medical read) |
| View patient list | No | No | Only with Confirmed/Completed appt. | User accounts only |
| Add/Edit diagnosis, prescription, report files | No | No | Assigned Confirmed/Completed only | **No (403)** |
| Read medical text contents | No | Own only | Assigned Confirmed/Completed only | **No (403)** |
| Download report files | No | Own only | Assigned Confirmed/Completed only | **No (403)** |
| Manage users, create Doctor accounts, manage departments | No | No | No | Yes |
| View analytics & export CSV / print view | No | No | No | Yes |
| View Audit Log metadata | No | No | No | Yes (no medical plaintext) |

> **Important Viva Note:** Even though Django has a built-in superuser admin panel, our custom application views strictly block Admin accounts from reading decrypted diagnosis, prescription, notes, or downloading report files. For medical privacy, Django Admin must also not expose decrypted medical contents or file links to Clinic Admin accounts.

---

## 3. Functional Requirements

Each requirement has a unique ID formatted as `FR-<MODULE>-<NUMBER>`.

### 3.1 Accounts & Authentication (`ACC`)

| ID | Requirement | Role(s) | Priority |
| :--- | :--- | :--- | :--- |
| **FR-ACC-01** | The system shall use a custom `User` model with email address as the unique login identifier, a required `role` field (`PATIENT`, `DOCTOR`, `ADMIN`), password hashing, and active status. | All | High |
| **FR-ACC-02** | Guests shall be able to self-register as a **Patient** account only (email, full name, phone, password). The form shall reject or ignore any attempt to specify `DOCTOR` or `ADMIN` roles. | Guest | High |
| **FR-ACC-03** | **Admin** shall be able to create **Doctor** accounts (email, password or reset link, full name, department, specialization, license/registration number, consultation details) and manage all user accounts (list, search, activate/deactivate). | Admin | High |
| **FR-ACC-04** | Registered active users shall be able to log in using email and password and be redirected to their role-specific dashboard. | All | High |
| **FR-ACC-05** | Authenticated users shall be able to log out securely via a POST request with CSRF protection. | All | High |
| **FR-ACC-06** | Users shall be able to reset a forgotten password using a time-limited token link sent via email (Django console email backend in development). | All | High |
| **FR-ACC-07** | The system shall limit repeated failed login attempts per account/IP within a configurable window and display a clear error message indicating temporary lockout. | All | High |
| **FR-ACC-08** | Authenticated sessions shall expire automatically after a configurable period of inactivity (session timeout) and redirect to the login page. | All | High |
| **FR-ACC-09** | Patients shall be able to view and edit their own `PatientProfile` (full name, phone, date of birth, gender, address, blood group, emergency contact). | Patient | High |
| **FR-ACC-10** | Doctors shall be able to view and edit permitted fields of their own `DoctorProfile` (bio, qualification, phone) without changing their own role or account status. | Doctor | Medium |
| **FR-ACC-11** | Every view, action endpoint, and file download shall verify authentication and role/object-level authorization on the server, returning `403 Forbidden` (or redirecting to login for anonymous users) on unauthorized access. | All | High |

---

### 3.2 Departments, Doctors & Availability (`DOC`)

| ID | Requirement | Role(s) | Priority |
| :--- | :--- | :--- | :--- |
| **FR-DOC-01** | Admin shall be able to create, view, edit, and deactivate clinical **Departments** (e.g., General Medicine, Pediatrics, Dermatology, Orthopedics, Gynecology). | Admin | High |
| **FR-DOC-02** | Admin shall be able to assign each Doctor to a Department and update their `DoctorProfile` status (active/inactive). | Admin | High |
| **FR-DOC-03** | Patients (and visitors) shall be able to browse active doctors and filter/search by **Department** and name/specialization. | Patient, Guest | High |
| **FR-DOC-04** | Patients shall be able to view a doctor's public profile showing department, qualification, specialization, working days, and upcoming available slots. | Patient | High |
| **FR-DOC-05** | Doctors shall be able to configure their weekly working days and time slots (`Availability`: day of week, start time, end time, slot duration in minutes, active status). | Doctor | High |
| **FR-DOC-06** | Working days shall default to **Sunday–Friday working, Saturday off** (standard clinic schedule in Nepal), while remaining configurable per doctor. | Doctor, Admin | High |
| **FR-DOC-07** | The server shall validate availability entries so that end time is after start time, slot duration is positive, and overlapping availability windows for the same doctor on the same day are rejected. | Doctor, Admin | High |
| **FR-DOC-08** | Admin shall be able to view and manage doctor availability schedules if a doctor requires administrative adjustment. | Admin | Medium |

---

### 3.3 Appointments & Booking Rules (`APT`)

#### Allowed Status Transitions
| Current Status | Allowed Next Status | Allowed Actor(s) | Slot Effect |
| :--- | :--- | :--- | :--- |
| *(New)* | `Pending` | Patient | Holds slot |
| `Pending` | `Confirmed` | Doctor (assigned), Admin | Holds slot |
| `Pending` | `Rejected` | Doctor (assigned), Admin | Frees slot |
| `Pending` | `Cancelled` | Patient (own, ≥ 2 hrs before), Admin | Frees slot |
| `Confirmed` | `Completed` | Doctor (assigned) | Frees slot |
| `Confirmed` | `No-show` | Doctor (assigned) | Frees slot |
| `Confirmed` | `Cancelled` | Patient (own, ≥ 2 hrs before), Admin | Frees slot |
| `Completed`, `No-show`, `Rejected`, `Cancelled` | *(None — terminal)* | — | Slot already free |

> **Note:** Although terminal statuses free the slot record rule-wise, booking in the past is always blocked by `FR-APT-02`.

| ID | Requirement | Role(s) | Priority |
| :--- | :--- | :--- | :--- |
| **FR-APT-01** | Patients shall be able to book an appointment by selecting a doctor, date, and available time slot, optionally adding a short reason for visit. New bookings start in `Pending` status. | Patient | High |
| **FR-APT-02** | The server shall reject any booking or reschedule for a date/time in the past (evaluated in `Asia/Kathmandu`). | Patient | High |
| **FR-APT-03** | The server shall reject any booking or reschedule outside the doctor's active configured working days and slot intervals (e.g., Saturday if not enabled for that doctor). | Patient | High |
| **FR-APT-04** | Only `Pending` and `Confirmed` appointments shall hold a doctor's date/time slot. `Cancelled`, `Rejected`, `Completed`, and `No-show` appointments shall release the slot. | System | High |
| **FR-APT-05** | The system shall prevent double booking of the same doctor and slot **even under simultaneous requests**. Because MySQL 8.4 ignores Django's conditional unique constraints (`UniqueConstraint(condition=...)`), booking and rescheduling shall execute inside an atomic database transaction (`transaction.atomic()`) using row-level locking (`select_for_update()`) on the doctor's lockable row before checking conflicts and inserting/updating. | System | High |
| **FR-APT-06** | Patients shall be able to **reschedule** their own `Pending` or `Confirmed` appointment to another valid future available slot up to **2 hours before** the currently scheduled start time. A rescheduled appointment shall automatically return to `Pending` status. | Patient | High |
| **FR-APT-07** | Patients shall be able to **cancel** their own `Pending` or `Confirmed` appointment up to **2 hours before** the scheduled start time. The UI shall prompt for confirmation before cancelling. | Patient | High |
| **FR-APT-08** | The server shall reject patient reschedule or cancel requests made less than 2 hours before the appointment start time with a clear message. | Patient | High |
| **FR-APT-09** | Doctors shall be able to **Confirm** or **Reject** `Pending` appointments assigned to them (with optional rejection reason/note). | Doctor | High |
| **FR-APT-10** | Doctors shall be able to mark `Confirmed` appointments assigned to them as **Completed** or **No-show**. | Doctor | High |
| **FR-APT-11** | All invalid status transitions (e.g., `Completed` → `Confirmed`, `Rejected` → `Confirmed`, `Pending` → `Completed`) shall be blocked server-side. | System | High |
| **FR-APT-12** | Admin shall be able to list, search, filter (by date, doctor, department, status), and manage appointment statuses (e.g., cancel/confirm/reject) without viewing medical record contents. | Admin | High |
| **FR-APT-13** | Each role shall have a dedicated dashboard showing relevant summaries: upcoming/past appointments (Patient), today's queue and pending requests (Doctor), and system-wide operational counts (Admin). | All | High |

---

### 3.4 Medical Records & Report Files (`REC`)

| ID | Requirement | Role(s) | Priority |
| :--- | :--- | :--- | :--- |
| **FR-REC-01** | Doctors shall be able to view the patient list and history **only** for patients who have at least one `Confirmed` or `Completed` appointment with that doctor. Attempts to access other patients shall return `403 Forbidden`. | Doctor | High |
| **FR-REC-02** | Doctors shall be able to create a `MedicalRecord` (diagnosis, prescription, clinical notes) linked to a `Confirmed` or `Completed` appointment with that doctor. | Doctor | High |
| **FR-REC-03** | Doctors shall be able to update a `MedicalRecord` they created (or for patients they are authorized to treat under `FR-REC-01`), with every update recorded in `AuditLog`. | Doctor | High |
| **FR-REC-04** | Sensitive medical text fields (`diagnosis`, `prescription`, `notes`) shall be encrypted at rest in MySQL using symmetric **Fernet** encryption with the secret key loaded from `.env`. | System | High |
| **FR-REC-05** | Doctors shall be able to attach `ReportFile` uploads (e.g., lab reports, scans) to an authorized `MedicalRecord`. The server shall accept **PDF, JPG, and PNG only**, validate both file extension and file content/signature, and enforce a maximum size of **5 MB**. | Doctor | High |
| **FR-REC-06** | Patients shall be able to view their own medical records (decrypted for display) and download their own report files. They shall be blocked from viewing any other patient's records or files. | Patient | High |
| **FR-REC-07** | Report files shall **not** be served publicly via static/media URLs. Every download shall pass through a permission-checked Django view with safe headers (`Content-Disposition: attachment` or verified inline PDF/image display, `X-Content-Type-Options: nosniff`). | System | High |
| **FR-REC-08** | **Admin** accounts shall be strictly prohibited from reading decrypted medical record contents (diagnosis, prescription, notes) and from downloading report files; all direct URL attempts shall return `403 Forbidden`. | Admin | High |
| **FR-REC-09** | The system shall create an immutable `AuditLog` entry whenever a `MedicalRecord` or `ReportFile` is **viewed, created, updated, or downloaded**, capturing actor user, action type, target model/ID, timestamp, IP address (if available), and non-sensitive metadata. Plaintext medical content shall **never** be written to `AuditLog`. | System | High |

---

### 3.5 Notifications & Reminders (`NOT`)

| ID | Requirement | Role(s) | Priority |
| :--- | :--- | :--- | :--- |
| **FR-NOT-01** | The system shall generate **in-app notifications** for key appointment events: booking created, confirmed, rejected, rescheduled, cancelled, completed, and next-day reminder. | All | High |
| **FR-NOT-02** | Users shall be able to view only their own notifications, see an unread count indicator, and mark individual or all notifications as read. | All | High |
| **FR-NOT-03** | The system shall send **email notifications** for appointment events using Django's email framework, configured to use the **console email backend** in development. | All | High |
| **FR-NOT-04** | The system shall provide a custom Django management command (e.g., `send_appointment_reminders`) that identifies upcoming `Confirmed` appointments scheduled for the **next calendar day** in `Asia/Kathmandu` and sends reminder notifications (in-app and email). | System | High |
| **FR-NOT-05** | Next-day reminders shall be **sent only once per appointment** (tracked using a database field such as `reminder_sent_at`), so running the management command multiple times does not create duplicate emails or in-app notifications. | System | High |
| **FR-NOT-06** | If an individual email fails to send, the system shall log the error without aborting the batch or altering the appointment status, and shall not falsely mark the reminder as sent. | System | Medium |

---

### 3.6 Analytics & Reporting (`ANA`)

| ID | Requirement | Role(s) | Priority |
| :--- | :--- | :--- | :--- |
| **FR-ANA-01** | Admin shall have access to an analytics dashboard with date-range filtering and summary metrics (total appointments, completed visits, pending requests, cancellation rate). | Admin | High |
| **FR-ANA-02** | The dashboard shall display **Appointments Over Time** (daily/monthly counts over the selected period) using lightweight local rendering (HTML/CSS/vanilla JS SVG or Canvas — no external charting CDN or frontend framework). | Admin | High |
| **FR-ANA-03** | The dashboard shall display **Patient Visits** (count of `Completed` appointments and unique patients visited over the selected period). | Admin | High |
| **FR-ANA-04** | The dashboard shall display **Demand by Department** (number of appointments grouped by department). | Admin | High |
| **FR-ANA-05** | The dashboard shall display **Busiest Hours** (distribution of appointments grouped by scheduled hour of the day in `Asia/Kathmandu`). | Admin | High |
| **FR-ANA-06** | The dashboard shall calculate and display **Cancellation Rate** (`Cancelled appointments ÷ Total booked appointments × 100`, with clear handling when total is 0). | Admin | High |
| **FR-ANA-07** | Admin shall be able to export filtered appointment/analytics reports as a **CSV file** (with safe cell escaping against spreadsheet formula injection) and view a **print-friendly report page** (`@media print` stylesheet). Neither export shall include medical record contents. | Admin | High |

---

## 4. Non-Functional Requirements

| ID | Category | Requirement |
| :--- | :--- | :--- |
| **NFR-USE-01** | Usability | The UI shall use simple, clear English suitable for clinic staff and patients with basic computer skills. |
| **NFR-USE-02** | Usability | All pages shall be mobile-friendly and responsive using clean CSS media queries, with separate role-specific dashboards and clear navigation. |
| **NFR-USE-03** | Usability | Forms shall display helpful, field-level validation messages and preserve safe user inputs on error. Destructive actions (e.g., cancelling an appointment) shall request confirmation first. |
| **NFR-SEC-01** | Security | Passwords shall be hashed using Django's built-in secure password hashing (`PBKDF2` by default) and validated with Django password validators. |
| **NFR-SEC-02** | Security | All state-changing HTTP requests (POST) shall be protected by Django CSRF tokens. |
| **NFR-SEC-03** | Security | All input validation and business rules shall be enforced server-side (JavaScript validation is only a UX enhancement). |
| **NFR-SEC-04** | Security | Sensitive configuration values (`SECRET_KEY`, database credentials, `FERNET_KEY`, email settings, `DEBUG`) shall be loaded from environment variables (`.env`), never hard-coded or committed. `.env.example`, `requirements.txt`, and `.gitignore` shall be provided. |
| **NFR-SEC-05** | Security | Medical text (`diagnosis`, `prescription`, `notes`) shall be encrypted with Fernet at rest. Losing or corrupting the key shall be clearly documented in the technical guide. |
| **NFR-SEC-06** | Security | Uploaded files shall be validated (PDF/JPG/PNG only, max 5 MB), stored with sanitized/randomized filenames outside publicly browsable static directories, and served strictly through permission-checked views. |
| **NFR-SEC-07** | Security | Login brute-force protection (attempt limit) and inactivity session timeout shall be active on all accounts. |
| **NFR-SEC-08** | Security | Database queries shall use Django ORM parameterization to prevent SQL injection, and templates shall rely on default auto-escaping to prevent XSS. |
| **NFR-DAT-01** | Data Integrity | All date/time storage shall use timezone-aware datetimes (`USE_TZ = True`) with `TIME_ZONE = 'Asia/Kathmandu'` for clinic display, past-time checks, 2-hour cutoff checks, and next-day reminders. |
| **NFR-DAT-02** | Concurrency | Appointment booking and rescheduling shall remain consistent under concurrent requests against MySQL 8.4 InnoDB using transactions and row-level locking (`select_for_update()`). |
| **NFR-PER-01** | Performance | The app shall use lightweight local HTML/CSS/vanilla JS assets (no React/Vue/external CDN bloat) and optimized ORM queries (`select_related`, `prefetch_related`, database indexes) for fast loading on modest hardware and low-bandwidth connections. |
| **NFR-REL-01** | Reliability | Custom error pages (`403`, `404`, `500`) and clear flash messages shall guide users cleanly without exposing stack traces when `DEBUG=False`. |
| **NFR-SCA-01** | Maintainability | The codebase shall follow clean modular Django app boundaries (`accounts`, `doctors`, `appointments`, `records`, `notifications`, `analytics`) with documented helper functions, a seed command using fake demo data only, and automated unit/integration tests. |
| **NFR-COM-01** | Compatibility | Built and tested on **Python 3.12**, **Django 5.2 LTS**, and **MySQL 8.4**; UI compatible with modern desktop and mobile browsers (Chrome, Firefox, Edge, Safari). |

---

## 5. Core Data Model Scope (Summary)

Detailed ER diagrams, field types, constraints, and indexes will be documented in Phase 2 (`docs/design.md`). The required entities are:

1. **`User`** — Custom user model (email login, role, active flag, timestamps).
2. **`PatientProfile`** — One-to-one demographic/contact details for patients.
3. **`DoctorProfile`** — One-to-one professional details and department assignment for doctors.
4. **`Department`** — Clinical departments/specialties.
5. **`Availability`** — Doctor working days, start/end times, and slot duration (Saturday off by default).
6. **`Appointment`** — Patient, doctor, slot date/time, status, reason, reminder tracking timestamp.
7. **`MedicalRecord`** — Linked to appointment/patient/doctor; Fernet-encrypted diagnosis, prescription, and notes.
8. **`ReportFile`** — Attached PDF/JPG/PNG metadata (max 5 MB) linked to a `MedicalRecord`, stored privately.
9. **`Notification`** — In-app user notifications with read status and optional link.
10. **`AuditLog`** — Non-sensitive audit trail for medical record and report file views, creations, updates, and downloads.

---

## 6. Constraints, Assumptions & Out of Scope

### Constraints
- **Fixed Stack:** Python 3.12, Django 5.2 LTS, MySQL 8.4, Django templates, HTML, CSS, vanilla JavaScript (no frontend frameworks).
- **MySQL 8.4 Constraint Note:** Conditional unique indexes are ignored by MySQL, so double-booking prevention relies on InnoDB transactions + row locking.
- **Privacy & Demo Data:** Fake demo data only via a management seed command; no real patient data stored.
- **Approval-Gated Waterfall:** Each phase requires summary, verification steps, user approval, and a Git commit before moving forward.

### Assumptions
- Single clinic facility operating in `Asia/Kathmandu` (NPT, UTC+5:45).
- Gregorian calendar (AD) used for database storage and HTML date pickers.
- Saturday is non-working by default unless explicitly enabled by a doctor or admin.
- Development environment uses Django's console email backend (SMTP can be configured later via `.env`).
- Interface language is simple English.

### Out of Scope (Not Built Without Explicit Approval)
- Online payment gateways (e.g., eSewa, Khalti, cards).
- Paid SMS or WhatsApp gateway integration.
- Multi-clinic / multi-branch tenancy or hospital ward/bed management.
- Pharmacy inventory, lab analyzer integration, or billing/invoicing.
- Video telemedicine / live chat consultations.
- Nepali Bikram Sambat (BS) calendar conversion.
- Full offline Progressive Web App (PWA) data synchronization.
- Third-party frontend frameworks or heavy external CDN dependencies.

---

## 7. Traceability Plan (Forward Link to Phases 2–4)

| Phase | Artifact / Deliverable | Links to Requirements |
| :--- | :--- | :--- |
| **Phase 2** | `docs/design.md` (Use Case, DFD 0/1, ER, Class, Schema, Wireframes) | Covers all `FR-*` and `Data Model` items |
| **Phase 3 — Module 1** | `accounts` | `FR-ACC-01` – `FR-ACC-11`, `NFR-SEC-01`–`04`, `NFR-SEC-07` |
| **Phase 3 — Module 2** | `doctors` | `FR-DOC-01` – `FR-DOC-08` |
| **Phase 3 — Module 3** | `appointments` | `FR-APT-01` – `FR-APT-13`, `NFR-DAT-01`–`02` |
| **Phase 3 — Module 4** | `records` | `FR-REC-01` – `FR-REC-09`, `NFR-SEC-05`–`06` |
| **Phase 3 — Module 5** | `notifications` | `FR-NOT-01` – `FR-NOT-06` |
| **Phase 3 — Module 6** | `analytics` | `FR-ANA-01` – `FR-ANA-07`, `NFR-PER-01` |
| **Phase 4** | Automated Tests & Test Case Table | Every `FR-*` & key `NFR-*` mapped to pass/fail test output |
| **Phase 5** | Setup Guide, User Manual, Technical Docs | `NFR-SCA-01`, `NFR-COM-01`, full viva readiness |

---

## 8. Items to Confirm Before Locking Phase 1

1. **Report Title:** Proposal cover says *"Health Appointment & Patient Report System"*, while body text and specification say *"Health Appointment & Patient Record System"*. This document uses **Record** — confirm if this matches your final report title.
2. **Cancellation Rate Formula (`FR-ANA-06`):** Defined here as `Cancelled ÷ Total Booked Appointments × 100`. Confirm if you prefer excluding `Rejected` from the denominator or keeping all appointments.
3. **Reminder on Reschedule (`FR-NOT-05`):** When a patient reschedules a `Confirmed` appointment (returning it to `Pending`), should `reminder_sent_at` be reset so the patient gets a reminder once the **new** date is confirmed? *(Recommended: Yes.)*

---

## 9. References (From Proposal)

1. Gauchan, B., Sherchan, R., Tiwari, S., & Khadka, K. B. (2022). Preliminary considerations for electronic medical record in public hospitals of Gandaki province, Nepal. *Journal of General Practice and Emergency Medicine of Nepal*, 9(13), 52–55. https://doi.org/10.59284/jgpeman42
2. Naga Siri, T. D. D., Ragavalli, N. L., Devi, T. D., Keerthi, R. S., & Satya Sri, T. R. (2023). An online hospital appointment booking and management system. *International Journal of Engineering Research & Technology*, 15(1). https://www.ijert.org/an-online-hospital-appointment-booking-and-management-system-ijertv15is010569
3. Nepal Health Research Council. (2019). *Evaluation of electronic medical recording system in Nepal*. https://nhrc.gov.np/wp-content/uploads/2019/04/Evaluation-of-Electronic-Medical-CTP.pdf
4. Paudel, B. P. (2025). Medical records: Present status and ways forward in Nepal. *International Journal of Research and Innovation in Social Science*, 9(3), 749–758. https://rsisinternational.org/journals/ijriss/articles/medical-records-present-status-and-ways-forward-in-nepal/
5. Ranjan, R., Anwar, S., & Garg, N. (2023). Design and implementation of a secure web-based healthcare appointment booking system. *International Journal of Creative and Open Research in Engineering and Management*. https://www.researchgate.net/publication/406083284_Design_and_Implementation_of_a_Secure_Web-Based_Healthcare_Appointment_Booking_System
6. Smart Software Ltd. (n.d.). *Best hospital management system in Bangladesh*. https://www.smartsoftware.com.bd/hospital-management
7. Watkinson-Powell, A., & Lee, A. (2012). Benefits of an electronic medical records system in rural Nepal. *Journal of Nepal Medical Association*, 52(188), 196–200. https://doi.org/10.31729/jnma.379
8. World Bank. (2023). *Electronic health records in Nepal: Readiness assessment*. https://documents1.worldbank.org/curated/en/099431112112339951/pdf/IDU099b7af14050e0881109b16c839125e.pdf
