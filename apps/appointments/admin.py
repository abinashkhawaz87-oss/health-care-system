from django.contrib import admin

from apps.appointments.models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("id", "patient", "doctor", "appointment_date", "start_time", "status", "reminder_sent_at")
    list_filter = ("status", "appointment_date", "doctor__department")
    search_fields = ("patient__user__full_name", "doctor__user__full_name")
