from django.urls import path

from apps.doctors import views

app_name = "doctors"

urlpatterns = [
    path("", views.doctor_list, name="list"),
    path("<int:doctor_id>/", views.doctor_detail, name="detail"),
    path("my-availability/", views.manage_availability, name="my_availability"),
    path("availability/<int:availability_id>/toggle/", views.toggle_availability, name="toggle_availability"),
    path("availability/<int:availability_id>/delete/", views.delete_availability, name="delete_availability"),
    # Admin management
    path("admin/departments/", views.admin_departments, name="admin_departments"),
    path("admin/departments/<int:dept_id>/edit/", views.admin_department_edit, name="admin_department_edit"),
    path("admin/doctors/", views.admin_doctors_list, name="admin_doctors"),
    path("admin/doctors/<int:doctor_id>/edit/", views.admin_doctor_edit, name="admin_doctor_edit"),
    path("admin/doctors/<int:doctor_id>/availability/", views.manage_availability, name="admin_doctor_availability"),
]
