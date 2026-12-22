from django.contrib import admin

from apps.doctors.models import Availability, Department, DoctorProfile


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "department", "specialization", "nmc_number", "consultation_fee", "is_active")
    list_filter = ("department", "is_active")
    search_fields = ("user__full_name", "specialization", "nmc_number")


@admin.register(Availability)
class AvailabilityAdmin(admin.ModelAdmin):
    list_display = ("doctor", "day_of_week", "start_time", "end_time", "slot_duration_minutes", "is_active")
    list_filter = ("day_of_week", "is_active", "doctor__department")
