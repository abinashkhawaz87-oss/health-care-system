from django.urls import path

from apps.records import views

app_name = "records"

urlpatterns = [
    path("my/", views.patient_records_list, name="patient_list"),
    path("patients/", views.doctor_patients_list, name="doctor_patients"),
    path("patients/<int:patient_id>/", views.doctor_patient_history, name="doctor_patient_history"),
    path("appointment/<int:appointment_id>/edit/", views.record_create_or_edit, name="create_or_edit"),
    path("<int:record_id>/", views.record_detail, name="detail"),
    path("<int:record_id>/upload/", views.upload_report_file, name="upload_file"),
    path("files/<int:report_id>/download/", views.download_report_file, name="download_file"),
    path("audit-logs/", views.admin_audit_logs, name="admin_audit_logs"),
]
