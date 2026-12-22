"""Admin analytics dashboard, CSV export, and print-friendly report views."""
import csv
import json

from django.http import HttpResponse
from django.shortcuts import render

from apps.accounts.models import User
from apps.analytics.services import build_analytics_context, parse_date_range, safe_csv_cell
from config.security import role_required


@role_required(User.Role.ADMIN)
def dashboard(request):
    start_date, end_date = parse_date_range(
        request.GET.get("start", "").strip(),
        request.GET.get("end", "").strip(),
    )
    ctx = build_analytics_context(start_date, end_date)
    ctx["timeline_json"] = json.dumps(ctx["timeline"])
    ctx["department_json"] = json.dumps(ctx["by_department"])
    ctx["hours_json"] = json.dumps(ctx["busiest_hours"])
    return render(request, "analytics/dashboard.html", ctx)


@role_required(User.Role.ADMIN)
def export_csv(request):
    start_date, end_date = parse_date_range(
        request.GET.get("start", "").strip(),
        request.GET.get("end", "").strip(),
    )
    ctx = build_analytics_context(start_date, end_date)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="clinic_report_{start_date.isoformat()}_to_{end_date.isoformat()}.csv"'
    )
    response["X-Content-Type-Options"] = "nosniff"

    writer = csv.writer(response)
    writer.writerow(
        [
            "Appointment ID",
            "Date",
            "Start Time",
            "End Time",
            "Department",
            "Doctor",
            "Patient Name",
            "Status",
        ]
    )
    for appt in ctx["appointments"]:
        writer.writerow(
            [
                appt.pk,
                appt.appointment_date.isoformat(),
                appt.start_time.strftime("%H:%M"),
                appt.end_time.strftime("%H:%M"),
                safe_csv_cell(appt.doctor.department.name),
                safe_csv_cell(appt.doctor.user.full_name),
                safe_csv_cell(appt.patient.user.full_name),
                safe_csv_cell(appt.get_status_display()),
            ]
        )
    return response


@role_required(User.Role.ADMIN)
def print_report(request):
    start_date, end_date = parse_date_range(
        request.GET.get("start", "").strip(),
        request.GET.get("end", "").strip(),
    )
    ctx = build_analytics_context(start_date, end_date)
    return render(request, "analytics/print_report.html", ctx)
