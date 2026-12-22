from django.urls import path

from apps.appointments import views

app_name = "appointments"

urlpatterns = [
    path("dashboard/patient/", views.patient_dashboard, name="patient_dashboard"),
    path("dashboard/doctor/", views.doctor_dashboard, name="doctor_dashboard"),
    path("dashboard/admin/", views.admin_dashboard, name="admin_dashboard"),
    # Patient actions
    path("my/", views.patient_appointments_list, name="patient_list"),
    path("book/<int:doctor_id>/", views.book_view, name="book"),
    path("slots/<int:doctor_id>/", views.available_slots_api, name="slots_api"),
    path("<int:appointment_id>/reschedule/", views.reschedule_view, name="reschedule"),
    # Doctor & Admin lists
    path("doctor/", views.doctor_appointments_list, name="doctor_list"),
    path("admin/", views.admin_appointments_list, name="admin_list"),
    # Status transitions (POST only)
    path("<int:appointment_id>/status/<str:new_status>/", views.update_status_view, name="update_status"),
]
