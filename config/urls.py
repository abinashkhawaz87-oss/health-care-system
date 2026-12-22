"""Root URL configuration for Health Appointment & Patient Record System."""
from django.contrib import admin
from django.urls import include, path

from config import views as core_views

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", core_views.home, name="home"),
    path("dashboard/", core_views.dashboard_redirect, name="dashboard"),
    path("accounts/", include("apps.accounts.urls")),
    path("doctors/", include("apps.doctors.urls")),
    path("appointments/", include("apps.appointments.urls")),
    path("records/", include("apps.records.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("analytics/", include("apps.analytics.urls")),
]

handler403 = "config.views.error_403"
handler404 = "config.views.error_404"
handler500 = "config.views.error_500"
