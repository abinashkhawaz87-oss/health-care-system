"""Shared top-level views: home page, role dashboard router, and error pages."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from apps.doctors.models import Department, DoctorProfile


def home(request):
    """Public landing page showcasing departments and clinic features."""
    departments = Department.objects.filter(is_active=True).order_by("name")[:6]
    doctor_count = DoctorProfile.objects.filter(is_active=True, user__is_active=True).count()
    return render(
        request,
        "home.html",
        {
            "departments": departments,
            "doctor_count": doctor_count,
            "department_count": Department.objects.filter(is_active=True).count(),
        },
    )


@login_required
def dashboard_redirect(request):
    """Redirect each user role to its dedicated dashboard."""
    role = request.user.role
    if role == "PATIENT":
        return redirect("appointments:patient_dashboard")
    if role == "DOCTOR":
        return redirect("appointments:doctor_dashboard")
    if role == "ADMIN":
        return redirect("appointments:admin_dashboard")
    return redirect("home")


def error_403(request, exception=None):
    return render(request, "errors/403.html", {"message": str(exception) if exception else ""}, status=403)


def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def error_500(request):
    return render(request, "errors/500.html", status=500)
