"""Transactional appointment booking, locking, rescheduling, and state machine services."""
from datetime import datetime, timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.doctors.models import Availability, DoctorProfile
from apps.notifications.models import Notification
from apps.notifications.services import notify_user


def _make_aware_local(target_date, target_time):
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime.combine(target_date, target_time), tz)


def _find_matching_slot_end(doctor: DoctorProfile, target_date, start_time):
    """Verify (target_date, start_time) belongs to an active Availability window.

    Returns end_time if valid, otherwise raises ValidationError.
    """
    windows = Availability.objects.filter(
        doctor=doctor,
        day_of_week=target_date.weekday(),
        is_active=True,
    ).order_by("start_time")

    if not windows.exists():
        day_name = target_date.strftime("%A")
        raise ValidationError(f"{doctor.user.full_name} is not available on {day_name}s.")

    for window in windows:
        for slot_start, slot_end in window.generate_slots(target_date):
            if slot_start == start_time:
                return slot_end

    raise ValidationError("The selected time is outside this doctor's available slot schedule.")


def get_available_slots(doctor: DoctorProfile, target_date):
    """Return all configured slots for doctor on target_date with availability flags."""
    windows = Availability.objects.filter(
        doctor=doctor,
        day_of_week=target_date.weekday(),
        is_active=True,
    ).order_by("start_time")

    booked_times = set(
        Appointment.objects.filter(
            doctor=doctor,
            appointment_date=target_date,
            status__in=Appointment.ACTIVE_SLOT_STATUSES,
        ).values_list("start_time", flat=True)
    )

    now = timezone.now()
    slots = []
    for window in windows:
        for slot_start, slot_end in window.generate_slots(target_date):
            slot_dt = _make_aware_local(target_date, slot_start)
            is_past = slot_dt <= now
            is_booked = slot_start in booked_times
            slots.append(
                {
                    "start_time": slot_start,
                    "end_time": slot_end,
                    "start_str": slot_start.strftime("%H:%M"),
                    "end_str": slot_end.strftime("%H:%M"),
                    "is_past": is_past,
                    "is_booked": is_booked,
                    "is_available": not is_past and not is_booked,
                }
            )
    return slots


def book_appointment(patient, doctor: DoctorProfile, appointment_date, start_time, reason: str = "") -> Appointment:
    """Create a Pending appointment using a DB transaction + row-level lock on DoctorProfile.

    MySQL 8.4 ignores Django conditional UniqueConstraints, so locking the doctor
    row inside transaction.atomic() guarantees no double booking even under
    simultaneous requests.
    """
    if not doctor.is_active or not doctor.user.is_active:
        raise ValidationError("This doctor is currently not accepting appointments.")

    slot_dt = _make_aware_local(appointment_date, start_time)
    if slot_dt <= timezone.now():
        raise ValidationError("You cannot book an appointment in the past.")

    with transaction.atomic():
        locked_doctor = DoctorProfile.objects.select_for_update().select_related("user", "department").get(pk=doctor.pk)
        end_time = _find_matching_slot_end(locked_doctor, appointment_date, start_time)

        conflict = Appointment.objects.filter(
            doctor=locked_doctor,
            appointment_date=appointment_date,
            start_time=start_time,
            status__in=Appointment.ACTIVE_SLOT_STATUSES,
        ).exists()
        if conflict:
            raise ValidationError("That slot was just booked by another patient. Please pick a different time.")

        appointment = Appointment.objects.create(
            patient=patient,
            doctor=locked_doctor,
            appointment_date=appointment_date,
            start_time=start_time,
            end_time=end_time,
            status=Appointment.Status.PENDING,
            reason=reason.strip(),
        )

    date_str = appointment_date.strftime("%Y-%m-%d")
    time_str = start_time.strftime("%H:%M")
    notify_user(
        patient.user,
        title="Appointment Request Submitted",
        message=(
            f"Your appointment request with {doctor.user.full_name} ({doctor.department.name}) "
            f"on {date_str} at {time_str} (NPT) is Pending confirmation."
        ),
        kind=Notification.Kind.BOOKED,
        link="/appointments/my/",
    )
    notify_user(
        doctor.user,
        title="New Appointment Request",
        message=(
            f"{patient.user.full_name} requested an appointment on {date_str} at {time_str} (NPT). "
            f"Please confirm or reject it from your dashboard."
        ),
        kind=Notification.Kind.BOOKED,
        link="/appointments/doctor/",
    )
    return appointment


def reschedule_appointment(appointment: Appointment, new_date, new_start_time, actor: User) -> Appointment:
    """Reschedule a Pending/Confirmed appointment >= 2 hrs before start. Resets to Pending."""
    if actor.role != User.Role.PATIENT or appointment.patient.user_id != actor.id:
        raise PermissionDenied("Only the owning patient can reschedule this appointment.")

    if appointment.status not in Appointment.ACTIVE_SLOT_STATUSES:
        raise ValidationError("Only Pending or Confirmed appointments can be rescheduled.")

    if not appointment.can_patient_modify:
        raise ValidationError(
            f"Appointments can only be rescheduled at least {settings.MIN_CHANGE_HOURS_BEFORE} hours before the start time."
        )

    new_dt = _make_aware_local(new_date, new_start_time)
    if new_dt <= timezone.now():
        raise ValidationError("Please choose a future date and time.")

    with transaction.atomic():
        locked_doctor = DoctorProfile.objects.select_for_update().select_related("user", "department").get(pk=appointment.doctor_id)
        locked_appt = Appointment.objects.select_for_update().get(pk=appointment.pk)

        if locked_appt.status not in Appointment.ACTIVE_SLOT_STATUSES:
            raise ValidationError("This appointment can no longer be rescheduled.")
        if not locked_appt.can_patient_modify:
            raise ValidationError(
                f"Appointments can only be rescheduled at least {settings.MIN_CHANGE_HOURS_BEFORE} hours before the start time."
            )

        end_time = _find_matching_slot_end(locked_doctor, new_date, new_start_time)
        conflict = (
            Appointment.objects.filter(
                doctor=locked_doctor,
                appointment_date=new_date,
                start_time=new_start_time,
                status__in=Appointment.ACTIVE_SLOT_STATUSES,
            )
            .exclude(pk=locked_appt.pk)
            .exists()
        )
        if conflict:
            raise ValidationError("That time slot is already taken. Please select another slot.")

        old_label = f"{locked_appt.appointment_date} {locked_appt.start_time.strftime('%H:%M')}"
        locked_appt.appointment_date = new_date
        locked_appt.start_time = new_start_time
        locked_appt.end_time = end_time
        locked_appt.status = Appointment.Status.PENDING
        locked_appt.reminder_sent_at = None  # Reset so patient gets reminded for the new confirmed slot
        locked_appt.save()

    new_label = f"{new_date} {new_start_time.strftime('%H:%M')}"
    notify_user(
        locked_appt.patient.user,
        title="Appointment Rescheduled",
        message=(
            f"Your appointment with {locked_doctor.user.full_name} was moved from {old_label} "
            f"to {new_label} (NPT) and is now Pending confirmation."
        ),
        kind=Notification.Kind.RESCHEDULED,
        link="/appointments/my/",
    )
    notify_user(
        locked_doctor.user,
        title="Appointment Rescheduled",
        message=(
            f"{locked_appt.patient.user.full_name} rescheduled their appointment from {old_label} "
            f"to {new_label} (NPT). Status returned to Pending."
        ),
        kind=Notification.Kind.RESCHEDULED,
        link="/appointments/doctor/",
    )
    return locked_appt


def change_appointment_status(appointment: Appointment, new_status: str, actor: User, note: str = "") -> Appointment:
    """Enforce role permissions, 2-hour cutoff for patients, and valid status transitions."""
    if new_status not in Appointment.Status.values:
        raise ValidationError("Invalid appointment status.")

    with transaction.atomic():
        locked = Appointment.objects.select_for_update().select_related(
            "patient__user", "doctor__user", "doctor__department"
        ).get(pk=appointment.pk)

        if not locked.can_transition_to(new_status):
            raise ValidationError(
                f"Cannot change status from {locked.get_status_display()} to {Appointment.Status(new_status).label}."
            )

        # Enforce actor-specific rules
        if actor.role == User.Role.PATIENT:
            if locked.patient.user_id != actor.id or new_status != Appointment.Status.CANCELLED:
                raise PermissionDenied("You are not authorized to perform this status change.")
            if not locked.can_patient_modify:
                raise ValidationError(
                    f"Appointments can only be cancelled at least {settings.MIN_CHANGE_HOURS_BEFORE} hours before the start time."
                )
        elif actor.role == User.Role.DOCTOR:
            if locked.doctor.user_id != actor.id:
                raise PermissionDenied("You can only manage appointments assigned to you.")
            if new_status not in {
                Appointment.Status.CONFIRMED,
                Appointment.Status.REJECTED,
                Appointment.Status.COMPLETED,
                Appointment.Status.NO_SHOW,
            }:
                raise PermissionDenied("Doctors cannot set this status.")
        elif actor.role == User.Role.ADMIN:
            if new_status not in {
                Appointment.Status.CONFIRMED,
                Appointment.Status.REJECTED,
                Appointment.Status.CANCELLED,
            }:
                raise PermissionDenied("Admins can only confirm, reject, or cancel appointments.")
        else:
            raise PermissionDenied("Unauthorized action.")

        locked.status = new_status
        if note:
            locked.staff_note = note.strip()[:255]
        locked.save()

    date_str = locked.appointment_date.strftime("%Y-%m-%d")
    time_str = locked.start_time.strftime("%H:%M")
    status_label = locked.get_status_display()
    kind_map = {
        Appointment.Status.CONFIRMED: Notification.Kind.CONFIRMED,
        Appointment.Status.REJECTED: Notification.Kind.REJECTED,
        Appointment.Status.CANCELLED: Notification.Kind.CANCELLED,
        Appointment.Status.COMPLETED: Notification.Kind.COMPLETED,
        Appointment.Status.NO_SHOW: Notification.Kind.NO_SHOW,
    }
    kind = kind_map.get(new_status, Notification.Kind.SYSTEM)

    patient_msg = (
        f"Your appointment with {locked.doctor.user.full_name} on {date_str} at {time_str} (NPT) "
        f"is now {status_label}."
    )
    if note:
        patient_msg += f" Note: {note}"

    notify_user(
        locked.patient.user,
        title=f"Appointment {status_label}",
        message=patient_msg,
        kind=kind,
        link="/appointments/my/",
    )

    if new_status == Appointment.Status.CANCELLED:
        notify_user(
            locked.doctor.user,
            title="Appointment Cancelled",
            message=(
                f"{locked.patient.user.full_name} cancelled their appointment on {date_str} "
                f"at {time_str} (NPT). The slot is now free."
            ),
            kind=Notification.Kind.CANCELLED,
            link="/appointments/doctor/",
        )
    return locked
