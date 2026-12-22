"""Views for booking, rescheduling, cancelling, managing status, and role dashboards."""
from datetime import date, datetime, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import PatientProfile, User
from apps.appointments.models import Appointment
from apps.appointments.services import (
    book_appointment,
    change_appointment_status,
    get_available_slots,
    reschedule_appointment,
)
from apps.doctors.models import Department, DoctorProfile
from config.security import role_required


def _parse_date(date_str: str):
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _parse_time(time_str: str):
    try:
        return datetime.strptime(time_str, "%H:%M").time()
    except (TypeError, ValueError):
        return None


@role_required(User.Role.PATIENT)
def patient_dashboard(request):
    patient, _ = PatientProfile.objects.get_or_create(user=request.user)
    today = timezone.localdate()
    qs = Appointment.objects.select_related("doctor__user", "doctor__department").filter(patient=patient)
    upcoming = qs.filter(appointment_date__gte=today, status__in=Appointment.ACTIVE_SLOT_STATUSES).order_by(
        "appointment_date", "start_time"
    )[:5]
    stats = {
        "upcoming": qs.filter(appointment_date__gte=today, status__in=Appointment.ACTIVE_SLOT_STATUSES).count(),
        "completed": qs.filter(status=Appointment.Status.COMPLETED).count(),
        "cancelled": qs.filter(status=Appointment.Status.CANCELLED).count(),
        "records": patient.medical_records.count(),
    }
    departments = Department.objects.filter(is_active=True).order_by("name")
    return render(
        request,
        "appointments/patient_dashboard.html",
        {"upcoming": upcoming, "stats": stats, "departments": departments},
    )


@role_required(User.Role.DOCTOR)
def doctor_dashboard(request):
    doctor = get_object_or_404(DoctorProfile.objects.select_related("department"), user=request.user)
    today = timezone.localdate()
    qs = Appointment.objects.select_related("patient__user").filter(doctor=doctor)

    today_appointments = qs.filter(
        appointment_date=today,
        status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED],
    ).order_by("start_time")
    pending_requests = qs.filter(status=Appointment.Status.PENDING).order_by("appointment_date", "start_time")[:10]
    authorized_patients_count = (
        PatientProfile.objects.filter(
            appointments__doctor=doctor,
            appointments__status__in=[Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED],
        )
        .distinct()
        .count()
    )
    stats = {
        "today": today_appointments.count(),
        "pending": qs.filter(status=Appointment.Status.PENDING).count(),
        "confirmed": qs.filter(status=Appointment.Status.CONFIRMED).count(),
        "patients": authorized_patients_count,
    }
    return render(
        request,
        "appointments/doctor_dashboard.html",
        {
            "doctor": doctor,
            "today": today,
            "today_appointments": today_appointments,
            "pending_requests": pending_requests,
            "stats": stats,
        },
    )


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    today = timezone.localdate()
    qs = Appointment.objects.all()
    stats = {
        "patients": User.objects.filter(role=User.Role.PATIENT).count(),
        "doctors": DoctorProfile.objects.filter(is_active=True).count(),
        "departments": Department.objects.filter(is_active=True).count(),
        "today_appointments": qs.filter(appointment_date=today).count(),
        "pending": qs.filter(status=Appointment.Status.PENDING).count(),
        "total_appointments": qs.count(),
    }
    recent_appointments = (
        Appointment.objects.select_related("patient__user", "doctor__user", "doctor__department")
        .order_by("-created_at")[:8]
    )
    return render(
        request,
        "appointments/admin_dashboard.html",
        {"stats": stats, "recent_appointments": recent_appointments, "today": today},
    )


@role_required(User.Role.PATIENT)
def available_slots_api(request, doctor_id):
    """JSON endpoint returning available slots for a doctor and date."""
    doctor = get_object_or_404(DoctorProfile, pk=doctor_id, is_active=True)
    target_date = _parse_date(request.GET.get("date", ""))
    if not target_date:
        return JsonResponse({"error": "Invalid date format."}, status=400)
    slots = [
        {
            "start": s["start_str"],
            "end": s["end_str"],
            "is_available": s["is_available"],
            "is_booked": s["is_booked"],
            "is_past": s["is_past"],
        }
        for s in get_available_slots(doctor, target_date)
    ]
    return JsonResponse({"date": target_date.isoformat(), "day": target_date.strftime("%A"), "slots": slots})


@role_required(User.Role.PATIENT)
def book_view(request, doctor_id):
    doctor = get_object_or_404(
        DoctorProfile.objects.select_related("user", "department"),
        pk=doctor_id,
        is_active=True,
        user__is_active=True,
    )
    patient, _ = PatientProfile.objects.get_or_create(user=request.user)
    today = timezone.localdate()
    default_date = today + timedelta(days=1)
    selected_date = _parse_date(request.GET.get("date") or request.POST.get("appointment_date")) or default_date
    slots = get_available_slots(doctor, selected_date)

    if request.method == "POST":
        appt_date = _parse_date(request.POST.get("appointment_date", ""))
        start_time = _parse_time(request.POST.get("start_time", ""))
        reason = request.POST.get("reason", "").strip()
        if not appt_date or not start_time:
            messages.error(request, "Please select both a valid date and time slot.")
        else:
            try:
                book_appointment(patient, doctor, appt_date, start_time, reason=reason)
                messages.success(
                    request,
                    f"Appointment requested with {doctor.user.full_name} on {appt_date} at {start_time.strftime('%H:%M')}.",
                )
                return redirect("appointments:patient_list")
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
        slots = get_available_slots(doctor, appt_date or selected_date)

    return render(
        request,
        "appointments/book.html",
        {
            "doctor": doctor,
            "selected_date": selected_date.isoformat(),
            "selected_day_name": selected_date.strftime("%A"),
            "min_date": today.isoformat(),
            "slots": slots,
        },
    )


@role_required(User.Role.PATIENT)
def patient_appointments_list(request):
    patient, _ = PatientProfile.objects.get_or_create(user=request.user)
    status_filter = request.GET.get("status", "").strip().upper()
    appointments = (
        Appointment.objects.select_related("doctor__user", "doctor__department")
        .filter(patient=patient)
        .order_by("-appointment_date", "-start_time")
    )
    if status_filter in Appointment.Status.values:
        appointments = appointments.filter(status=status_filter)
    return render(
        request,
        "appointments/patient_list.html",
        {
            "appointments": appointments,
            "status_filter": status_filter,
            "statuses": Appointment.Status.choices,
        },
    )


@role_required(User.Role.PATIENT)
def reschedule_view(request, appointment_id):
    appointment = get_object_or_404(
        Appointment.objects.select_related("patient__user", "doctor__user", "doctor__department"),
        pk=appointment_id,
    )
    if appointment.patient.user_id != request.user.id:
        raise PermissionDenied("You can only reschedule your own appointments.")
    if not appointment.can_patient_modify:
        messages.error(request, "This appointment can no longer be rescheduled (must be at least 2 hours before start).")
        return redirect("appointments:patient_list")

    today = timezone.localdate()
    selected_date = _parse_date(request.GET.get("date") or request.POST.get("appointment_date")) or appointment.appointment_date
    slots = get_available_slots(appointment.doctor, selected_date)

    if request.method == "POST":
        new_date = _parse_date(request.POST.get("appointment_date", ""))
        new_time = _parse_time(request.POST.get("start_time", ""))
        if not new_date or not new_time:
            messages.error(request, "Please select a valid new date and time slot.")
        else:
            try:
                reschedule_appointment(appointment, new_date, new_time, request.user)
                messages.success(
                    request,
                    f"Appointment rescheduled to {new_date} at {new_time.strftime('%H:%M')} (status returned to Pending).",
                )
                return redirect("appointments:patient_list")
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
        slots = get_available_slots(appointment.doctor, new_date or selected_date)

    return render(
        request,
        "appointments/reschedule.html",
        {
            "appointment": appointment,
            "selected_date": selected_date.isoformat(),
            "selected_day_name": selected_date.strftime("%A"),
            "min_date": today.isoformat(),
            "slots": slots,
        },
    )


@role_required(User.Role.DOCTOR)
def doctor_appointments_list(request):
    doctor = get_object_or_404(DoctorProfile, user=request.user)
    status_filter = request.GET.get("status", "").strip().upper()
    date_filter = _parse_date(request.GET.get("date", ""))
    appointments = (
        Appointment.objects.select_related("patient__user")
        .filter(doctor=doctor)
        .order_by("-appointment_date", "start_time")
    )
    if status_filter in Appointment.Status.values:
        appointments = appointments.filter(status=status_filter)
    if date_filter:
        appointments = appointments.filter(appointment_date=date_filter)
    return render(
        request,
        "appointments/doctor_list.html",
        {
            "appointments": appointments,
            "status_filter": status_filter,
            "date_filter": date_filter.isoformat() if date_filter else "",
            "statuses": Appointment.Status.choices,
        },
    )


@role_required(User.Role.ADMIN)
def admin_appointments_list(request):
    status_filter = request.GET.get("status", "").strip().upper()
    dept_filter = request.GET.get("department", "").strip()
    date_filter = _parse_date(request.GET.get("date", ""))
    query = request.GET.get("q", "").strip()

    appointments = (
        Appointment.objects.select_related("patient__user", "doctor__user", "doctor__department")
        .order_by("-appointment_date", "-start_time")
    )
    if status_filter in Appointment.Status.values:
        appointments = appointments.filter(status=status_filter)
    if dept_filter.isdigit():
        appointments = appointments.filter(doctor__department_id=int(dept_filter))
    if date_filter:
        appointments = appointments.filter(appointment_date=date_filter)
    if query:
        appointments = appointments.filter(
            Q(patient__user__full_name__icontains=query) | Q(doctor__user__full_name__icontains=query)
        )

    departments = Department.objects.all().order_by("name")
    return render(
        request,
        "appointments/admin_list.html",
        {
            "appointments": appointments[:200],
            "status_filter": status_filter,
            "dept_filter": dept_filter,
            "date_filter": date_filter.isoformat() if date_filter else "",
            "query": query,
            "statuses": Appointment.Status.choices,
            "departments": departments,
        },
    )


@require_POST
@role_required(User.Role.PATIENT, User.Role.DOCTOR, User.Role.ADMIN)
def update_status_view(request, appointment_id, new_status):
    appointment = get_object_or_404(Appointment, pk=appointment_id)
    note = request.POST.get("staff_note", "").strip()
    try:
        updated = change_appointment_status(appointment, new_status.upper(), request.user, note=note)
        messages.success(request, f"Appointment #{updated.pk} updated to {updated.get_status_display()}.")
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    except PermissionDenied as exc:
        raise exc

    if request.user.role == User.Role.PATIENT:
        return redirect("appointments:patient_list")
    if request.user.role == User.Role.DOCTOR:
        return redirect(request.POST.get("next") or "appointments:doctor_list")
    return redirect(request.POST.get("next") or "appointments:admin_list")
