# System Design Document (`docs/design.md`)
## Health Appointment & Patient Record System

---

## 1. Use Case Diagram

```mermaid
flowchart LR
    Patient([Patient])
    Doctor([Doctor])
    Admin([Admin])

    subgraph Clinic["SwasthyaCare Clinic System"]
        UC1["Register / Login / Reset Password"]
        UC2["Edit Profile"]
        UC3["Browse Doctors by Department"]
        UC4["Book / Reschedule / Cancel Appointment"]
        UC5["View Own Records & Download Reports"]
        UC6["Receive Notifications & Reminders"]
        UC7["Set Working Days & Slots"]
        UC8["Confirm / Reject / Complete / No-show"]
        UC9["Add Encrypted Diagnosis, Prescription & Files"]
        UC10["Manage Users, Doctors & Departments"]
        UC11["Manage Appointments (No Medical Read)"]
        UC12["View Analytics & Export CSV / Print"]
        UC13["View Audit Log Metadata"]
    end

    Patient --- UC1
    Patient --- UC2
    Patient --- UC3
    Patient --- UC4
    Patient --- UC5
    Patient --- UC6

    Doctor --- UC1
    Doctor --- UC2
    Doctor --- UC7
    Doctor --- UC8
    Doctor --- UC9
    Doctor --- UC6

    Admin --- UC1
    Admin --- UC10
    Admin --- UC11
    Admin --- UC12
    Admin --- UC13
```

---

## 2. Data Flow Diagram — Level 0 (Context Diagram)

```mermaid
flowchart LR
    Patient([Patient]) -- "Registration, Booking Request,\nReschedule / Cancel" --> System["0. Health Appointment &\nPatient Record System"]
    System -- "Slot Options, Appointment Status,\nEncrypted Records, Reminders" --> Patient

    Doctor([Doctor]) -- "Schedule Rules, Confirm/Reject,\nDiagnosis, Prescription, Files" --> System
    System -- "Appointment Queue,\nAuthorized Patient History" --> Doctor

    Admin([Admin]) -- "Doctor Accounts, Departments,\nStatus Updates, Date Filters" --> System
    System -- "Analytics, CSV/Print Reports,\nAudit Log Metadata" --> Admin
```

---

## 3. Data Flow Diagram — Level 1

```mermaid
flowchart TD
    Patient([Patient])
    Doctor([Doctor])
    Admin([Admin])

    P1["1.0 Accounts & Auth"]
    P2["2.0 Doctors & Scheduling"]
    P3["3.0 Appointment Booking"]
    P4["4.0 Medical Records & Files"]
    P5["5.0 Notifications & Reminders"]
    P6["6.0 Analytics & Reports"]

    D1[("D1: Users & Profiles")]
    D2[("D2: Departments & Availability")]
    D3[("D3: Appointments")]
    D4[("D4: MedicalRecords & ReportFiles")]
    D5[("D5: Notifications")]
    D6[("D6: AuditLogs")]

    Patient --> P1
    Doctor --> P1
    Admin --> P1
    P1 <--> D1

    Admin --> P2
    Doctor --> P2
    Patient --> P2
    P2 <--> D2

    Patient --> P3
    Doctor --> P3
    Admin --> P3
    D2 --> P3
    P3 <--> D3
    P3 --> P5

    Doctor --> P4
    Patient --> P4
    D3 --> P4
    P4 <--> D4
    P4 --> D6

    P5 <--> D5
    P5 --> Patient
    P5 --> Doctor

    Admin --> P6
    D3 --> P6
    D2 --> P6
```

---

## 4. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USER ||--o| PATIENT_PROFILE : "has"
    USER ||--o| DOCTOR_PROFILE : "has"
    DEPARTMENT ||--o{ DOCTOR_PROFILE : "contains"
    DOCTOR_PROFILE ||--o{ AVAILABILITY : "defines"
    PATIENT_PROFILE ||--o{ APPOINTMENT : "books"
    DOCTOR_PROFILE ||--o{ APPOINTMENT : "attends"
    APPOINTMENT ||--o| MEDICAL_RECORD : "produces"
    MEDICAL_RECORD ||--o{ REPORT_FILE : "attaches"
    USER ||--o{ NOTIFICATION : "receives"
    USER ||--o{ AUDIT_LOG : "performs"

    USER {
        int id PK
        string email UK
        string full_name
        string phone
        string role
        bool is_active
    }
    PATIENT_PROFILE {
        int id PK
        int user_id FK
        date date_of_birth
        string gender
        string blood_group
        string address
    }
    DOCTOR_PROFILE {
        int id PK
        int user_id FK
        int department_id FK
        string specialization
        string qualification
        string nmc_number
        decimal consultation_fee
    }
    DEPARTMENT {
        int id PK
        string name UK
        text description
        bool is_active
    }
    AVAILABILITY {
        int id PK
        int doctor_id FK
        int day_of_week
        time start_time
        time end_time
        int slot_duration_minutes
        bool is_active
    }
    APPOINTMENT {
        int id PK
        int patient_id FK
        int doctor_id FK
        date appointment_date
        time start_time
        time end_time
        string status
        datetime reminder_sent_at
    }
    MEDICAL_RECORD {
        int id PK
        int appointment_id FK
        int patient_id FK
        int doctor_id FK
        text diagnosis_encrypted
        text prescription_encrypted
        text notes_encrypted
    }
    REPORT_FILE {
        int id PK
        int medical_record_id FK
        string file
        string original_filename
        string content_type
        int size_bytes
    }
    NOTIFICATION {
        int id PK
        int user_id FK
        string kind
        string title
        bool is_read
    }
    AUDIT_LOG {
        int id PK
        int actor_id FK
        string action
        string target_model
        int target_id
        string ip_address
    }
```

---

## 5. Class Diagram (Core Domain Model)

```mermaid
classDiagram
    class User {
        +String email
        +String full_name
        +String role
        +Boolean is_active
        +is_patient()
        +is_doctor()
        +is_admin_role()
    }
    class DoctorProfile {
        +String specialization
        +String qualification
        +Decimal consultation_fee
    }
    class Availability {
        +Integer day_of_week
        +Time start_time
        +Time end_time
        +Integer slot_duration_minutes
        +generate_slots(target_date)
    }
    class Appointment {
        +Date appointment_date
        +Time start_time
        +String status
        +DateTime reminder_sent_at
        +can_patient_modify()
        +can_transition_to(new_status)
    }
    class MedicalRecord {
        +Text diagnosis_encrypted
        +Text prescription_encrypted
        +Text notes_encrypted
        +diagnosis()
        +prescription()
        +notes()
    }

    User "1" --> "0..1" DoctorProfile
    DoctorProfile "1" --> "*" Availability
    DoctorProfile "1" --> "*" Appointment
    Appointment "1" --> "0..1" MedicalRecord
```

---

## 6. Key Design Decisions (For Viva Defense)

1. **Double-Booking Prevention on MySQL 8.4:** MySQL ignores conditional unique constraints (`UniqueConstraint(condition=...)`). Therefore, `book_appointment()` and `reschedule_appointment()` run inside `transaction.atomic()` and lock the doctor's row using `DoctorProfile.objects.select_for_update().get(pk=doctor.pk)` before checking active (`Pending`/`Confirmed`) conflicts.
2. **Encryption at Rest:** `MedicalRecord` stores only Fernet ciphertext (`gAAAAA...`) in `diagnosis_encrypted`, `prescription_encrypted`, and `notes_encrypted`, using `FERNET_KEY` loaded from `.env`.
3. **Private Report File Serving:** Uploaded PDF/JPG/PNG files (max 5 MB, validated by both extension and magic-byte header) are saved in `private_media/` outside `STATIC_URL`. Only permission-checked views stream them with `X-Content-Type-Options: nosniff`.
4. **Admin Privacy Boundary:** Admin views, analytics, CSV export, print view, and Django Admin never expose decrypted medical text or file download links.
5. **Once-Only Reminders:** `send_appointment_reminders` checks `reminder_sent_at IS NULL` under `select_for_update()` and updates the timestamp only after the email sends cleanly.

---

## 7. Wireframe Summary (Text Layout)

```text
+-------------------------------------------------------------------+
| [+] SwasthyaCare Clinic    Find Doctors | Dashboard | ... | Role  |
+-------------------------------------------------------------------+
| Page Heading / Context                           [Primary Action] |
+-----------------+-----------------+-----------------+-------------+
| KPI Card 1      | KPI Card 2      | KPI Card 3      | KPI Card 4  |
+-----------------+-----------------+-----------------+-------------+
| Main Card: Filter Bar  [ Search ] [ Status ] [ Date ] [ Apply ]   |
| Responsive Table: Date | Person | Details | Status Badge | Action |
+-------------------------------------------------------------------+
| SwasthyaCare Clinic · Bhadrapur, Jhapa, Nepal · Asia/Kathmandu    |
+-------------------------------------------------------------------+
```
