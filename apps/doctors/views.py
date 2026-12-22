"""Views for browsing doctors, managing departments, and configuring schedules."""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.doctors.forms import AvailabilityForm, DepartmentForm, DoctorProfileAdminForm
from apps.doctors.models import Availability, Department, DoctorProfile
from config.security import role_required


def doctor_list(request):
    """Public/patient view to browse and filter doctors by department or search text."""
    departments = Department.objects.filter(is_active=True).order_by("name")
    dept_id = request.GET.get("department", "").strip()
    query = request.GET.get("q", "").strip()

    doctors = (
        DoctorProfile.objects.select_related("user", "department")
        .filter(is_active=True, user__is_active=True, department__is_active=True)
        .order_by("department__name", "user__full_name")
    )
    if dept_id.isdigit():
        doctors = doctors.filter(department_id=int(dept_id))
    if query:
        doctors = doctors.filter(
            Q(user__full_name__icontains=query)
            | Q(specialization__icontains=query)
            | Q(department__name__icontains=query)
        )

    return render(
        request,
        "doctors/doctor_list.html",
        {
            "doctors": doctors,
            "departments": departments,
            "selected_department": dept_id,
            "query": query,
        },
    )


def doctor_detail(request, doctor_id):
    """Public profile page showing doctor details and weekly working schedule."""
    doctor = get_object_or_404(
        DoctorProfile.objects.select_related("user", "department"),
        pk=doctor_id,
        is_active=True,
        user__is_active=True,
    )
    # Show days in Nepal weekly order: Sunday (6), Mon (0), Tue (1), Wed (2), Thu (3), Fri (4), Sat (5)
    day_order = {6: 0, 0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6}
    availabilities = sorted(
        doctor.availabilities.filter(is_active=True),
        key=lambda a: (day_order.get(a.day_of_week, 9), a.start_time),
    )
    today_local = timezone.localdate().isoformat()
    return render(
        request,
        "doctors/doctor_detail.html",
        {"doctor": doctor, "availabilities": availabilities, "today_local": today_local},
    )


@role_required(User.Role.DOCTOR, User.Role.ADMIN)
def manage_availability(request, doctor_id=None):
    """Doctor manages own working days/slots; Admin can manage any doctor's schedule."""
    if request.user.role == User.Role.DOCTOR:
        doctor = get_object_or_404(DoctorProfile, user=request.user)
        if doctor_id is not None and doctor_id != doctor.pk:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied("You can only manage your own schedule.")
    else:
        doctor = get_object_or_404(DoctorProfile.objects.select_related("user", "department"), pk=doctor_id)

    form = AvailabilityForm(request.POST or None)
    if request.method == "POST":
        form.instance.doctor = doctor
        if form.is_valid():
            form.save()
            messages.success(request, "Availability slot added.")
            if request.user.role == User.Role.ADMIN:
                return redirect("doctors:admin_doctor_availability", doctor_id=doctor.pk)
            return redirect("doctors:my_availability")

    day_order = {6: 0, 0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6}
    slots = sorted(
        doctor.availabilities.all(),
        key=lambda a: (day_order.get(a.day_of_week, 9), a.start_time),
    )
    return render(
        request,
        "doctors/availability_manage.html",
        {"doctor": doctor, "slots": slots, "form": form},
    )


@require_POST
@role_required(User.Role.DOCTOR, User.Role.ADMIN)
def toggle_availability(request, availability_id):
    slot = get_object_or_404(Availability.objects.select_related("doctor"), pk=availability_id)
    if request.user.role == User.Role.DOCTOR and slot.doctor.user_id != request.user.id:
        from django.core.exceptions import PermissionDenied

        raise PermissionDenied("You can only modify your own schedule.")
    slot.is_active = not slot.is_active
    slot.save()
    status_label = "enabled" if slot.is_active else "disabled"
    messages.success(request, f"{slot.get_day_of_week_display()} schedule {status_label}.")
    if request.user.role == User.Role.ADMIN:
        return redirect("doctors:admin_doctor_availability", doctor_id=slot.doctor_id)
    return redirect("doctors:my_availability")


@require_POST
@role_required(User.Role.DOCTOR, User.Role.ADMIN)
def delete_availability(request, availability_id):
    slot = get_object_or_404(Availability.objects.select_related("doctor"), pk=availability_id)
    if request.user.role == User.Role.DOCTOR and slot.doctor.user_id != request.user.id:
        from django.core.exceptions import PermissionDenied

        raise PermissionDenied("You can only delete your own schedule.")
    doctor_id = slot.doctor_id
    slot.delete()
    messages.info(request, "Availability entry removed.")
    if request.user.role == User.Role.ADMIN:
        return redirect("doctors:admin_doctor_availability", doctor_id=doctor_id)
    return redirect("doctors:my_availability")


@role_required(User.Role.ADMIN)
def admin_departments(request):
    form = DepartmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Department saved.")
        return redirect("doctors:admin_departments")
    departments = Department.objects.all().order_by("name")
    return render(request, "doctors/admin_departments.html", {"departments": departments, "form": form})


@role_required(User.Role.ADMIN)
def admin_department_edit(request, dept_id):
    dept = get_object_or_404(Department, pk=dept_id)
    form = DepartmentForm(request.POST or None, instance=dept)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Department '{dept.name}' updated.")
        return redirect("doctors:admin_departments")
    return render(request, "doctors/admin_department_edit.html", {"department": dept, "form": form})


@role_required(User.Role.ADMIN)
def admin_doctors_list(request):
    doctors = DoctorProfile.objects.select_related("user", "department").order_by("department__name", "user__full_name")
    return render(request, "doctors/admin_doctors.html", {"doctors": doctors})


@role_required(User.Role.ADMIN)
def admin_doctor_edit(request, doctor_id):
    doctor = get_object_or_404(DoctorProfile.objects.select_related("user", "department"), pk=doctor_id)
    form = DoctorProfileAdminForm(request.POST or None, instance=doctor)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Updated profile for {doctor.user.full_name}.")
        return redirect("doctors:admin_doctors")
    return render(request, "doctors/admin_doctor_edit.html", {"doctor": doctor, "form": form})
