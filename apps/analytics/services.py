"""Analytics computation helpers (database-agnostic across MySQL 8.4 & SQLite)."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from django.utils import timezone

from apps.appointments.models import Appointment


def parse_date_range(start_str: str, end_str: str):
    today = timezone.localdate()
    default_start = today - timedelta(days=29)
    try:
        start_date = datetime.strptime(start_str, "%Y-%m-%d").date() if start_str else default_start
    except ValueError:
        start_date = default_start
    try:
        end_date = datetime.strptime(end_str, "%Y-%m-%d").date() if end_str else today
    except ValueError:
        end_date = today
    if end_date < start_date:
        start_date, end_date = end_date, start_date
    return start_date, end_date


def build_analytics_context(start_date, end_date):
    qs = Appointment.objects.select_related("doctor__user", "doctor__department", "patient__user").filter(
        appointment_date__gte=start_date,
        appointment_date__lte=end_date,
    )
    rows = list(qs.order_by("appointment_date", "start_time"))

    total = len(rows)
    completed = sum(1 for r in rows if r.status == Appointment.Status.COMPLETED)
    cancelled = sum(1 for r in rows if r.status == Appointment.Status.CANCELLED)
    pending = sum(1 for r in rows if r.status == Appointment.Status.PENDING)
    confirmed = sum(1 for r in rows if r.status == Appointment.Status.CONFIRMED)
    rejected = sum(1 for r in rows if r.status == Appointment.Status.REJECTED)
    no_show = sum(1 for r in rows if r.status == Appointment.Status.NO_SHOW)

    unique_patients_visited = len({r.patient_id for r in rows if r.status == Appointment.Status.COMPLETED})
    cancellation_rate = round((cancelled / total) * 100, 1) if total else 0.0

    # 1. Appointments over time (daily counts)
    by_day = Counter()
    visits_by_day = Counter()
    for r in rows:
        day_key = r.appointment_date.isoformat()
        by_day[day_key] += 1
        if r.status == Appointment.Status.COMPLETED:
            visits_by_day[day_key] += 1

    timeline = []
    span_days = (end_date - start_date).days
    if span_days <= 62:
        cur = start_date
        while cur <= end_date:
            key = cur.isoformat()
            timeline.append({"label": cur.strftime("%b %d"), "date": key, "total": by_day[key], "visits": visits_by_day[key]})
            cur += timedelta(days=1)
    else:
        for key in sorted(by_day.keys()):
            timeline.append({"label": key, "date": key, "total": by_day[key], "visits": visits_by_day[key]})

    # 2. Demand by department
    dept_counter = Counter(r.doctor.department.name for r in rows)
    by_department = [
        {"name": name, "count": count, "share": round((count / total) * 100, 1) if total else 0.0}
        for name, count in dept_counter.most_common()
    ]

    # 3. Busiest hours (in Asia/Kathmandu clinic schedule time)
    hour_counter = Counter(r.start_time.hour for r in rows)
    busiest_hours = [
        {"hour": h, "label": f"{h:02d}:00", "count": hour_counter[h]}
        for h in sorted(hour_counter.keys())
    ]
    peak_hour_label = (
        f"{hour_counter.most_common(1)[0][0]:02d}:00" if hour_counter else "—"
    )

    # Status breakdown
    status_breakdown = [
        {"label": "Pending", "count": pending},
        {"label": "Confirmed", "count": confirmed},
        {"label": "Completed", "count": completed},
        {"label": "Cancelled", "count": cancelled},
        {"label": "Rejected", "count": rejected},
        {"label": "No-show", "count": no_show},
    ]

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total": total,
        "completed": completed,
        "cancelled": cancelled,
        "pending": pending,
        "confirmed": confirmed,
        "rejected": rejected,
        "no_show": no_show,
        "unique_patients_visited": unique_patients_visited,
        "cancellation_rate": cancellation_rate,
        "peak_hour_label": peak_hour_label,
        "timeline": timeline,
        "by_department": by_department,
        "busiest_hours": busiest_hours,
        "status_breakdown": status_breakdown,
        "appointments": rows,
    }


def safe_csv_cell(value) -> str:
    """Neutralize spreadsheet formula injection characters (=, +, -, @)."""
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text
