"""Views for login, logout, registration, profiles, and admin user/doctor creation."""
from datetime import time

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.forms import (
    AdminCreateDoctorForm,
    AdminEditUserForm,
    LoginForm,
    PatientProfileForm,
    PatientRegisterForm,
    UserBasicEditForm,
)
from apps.accounts.models import PatientProfile, User
from apps.doctors.forms import DoctorProfileSelfForm
from apps.doctors.models import Availability, DoctorProfile
from config.security import (
    get_client_ip,
    is_login_locked,
    record_failed_login,
    reset_login_attempts,
    role_required,
)


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        password = form.cleaned_data["password"]
        ip = get_client_ip(request)

        locked, minutes = is_login_locked(email, ip)
        if locked:
            messages.error(
                request,
                f"Too many failed login attempts. Please wait about {minutes} minutes before trying again.",
            )
            return render(request, "accounts/login.html", {"form": form}, status=429)

        user = authenticate(request, username=email, password=password)
        if user is not None:
            if not user.is_active:
                messages.error(request, "This account has been deactivated. Please contact the clinic admin.")
                return render(request, "accounts/login.html", {"form": form})
            reset_login_attempts(email, ip)
            login(request, user)
            messages.success(request, f"Welcome back, {user.full_name}!")
            next_url = request.GET.get("next") or request.POST.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect("dashboard")

        attempts = record_failed_login(email, ip)
        from django.conf import settings

        remaining = max(0, settings.LOGIN_MAX_ATTEMPTS - attempts)
        if remaining == 0:
            messages.error(
                request,
                "Too many failed login attempts. Your login is temporarily locked for safety.",
            )
        else:
            messages.error(
                request,
                f"Invalid email or password. {remaining} attempt(s) remaining before temporary lockout.",
            )

    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out safely.")
    return redirect("home")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = PatientRegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(
            request,
            "Account created successfully! Please log in with your email and password.",
        )
        return redirect("accounts:login")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile_view(request):
    user = request.user
    if user.role == User.Role.PATIENT:
        profile, _ = PatientProfile.objects.get_or_create(user=user)
        user_form = UserBasicEditForm(request.POST or None, instance=user)
        profile_form = PatientProfileForm(request.POST or None, instance=profile)
        if request.method == "POST" and user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
        return render(
            request,
            "accounts/profile.html",
            {"user_form": user_form, "profile_form": profile_form, "profile_type": "patient"},
        )

    if user.role == User.Role.DOCTOR:
        doctor_profile = get_object_or_404(DoctorProfile, user=user)
        user_form = UserBasicEditForm(request.POST or None, instance=user)
        profile_form = DoctorProfileSelfForm(request.POST or None, instance=doctor_profile)
        if request.method == "POST" and user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
        return render(
            request,
            "accounts/profile.html",
            {"user_form": user_form, "profile_form": profile_form, "profile_type": "doctor"},
        )

    user_form = UserBasicEditForm(request.POST or None, instance=user)
    if request.method == "POST" and user_form.is_valid():
        user_form.save()
        messages.success(request, "Your account details have been updated.")
        return redirect("accounts:profile")
    return render(
        request,
        "accounts/profile.html",
        {"user_form": user_form, "profile_form": None, "profile_type": "admin"},
    )


@role_required(User.Role.ADMIN)
def admin_users_list(request):
    role_filter = request.GET.get("role", "").strip().upper()
    query = request.GET.get("q", "").strip()
    users = User.objects.all().order_by("role", "full_name")
    if role_filter in {User.Role.PATIENT, User.Role.DOCTOR, User.Role.ADMIN}:
        users = users.filter(role=role_filter)
    if query:
        users = users.filter(Q(full_name__icontains=query) | Q(email__icontains=query) | Q(phone__icontains=query))
    return render(
        request,
        "accounts/admin_users.html",
        {"users": users, "role_filter": role_filter, "query": query},
    )


@role_required(User.Role.ADMIN)
def admin_create_doctor(request):
    form = AdminCreateDoctorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = User.objects.create_user(
                email=form.cleaned_data["email"],
                full_name=form.cleaned_data["full_name"],
                phone=form.cleaned_data["phone"],
                password=form.cleaned_data["password"],
                role=User.Role.DOCTOR,
            )
            doctor = DoctorProfile.objects.create(
                user=user,
                department=form.cleaned_data["department"],
                specialization=form.cleaned_data["specialization"],
                qualification=form.cleaned_data["qualification"],
                nmc_number=form.cleaned_data["nmc_number"],
                consultation_fee=form.cleaned_data["consultation_fee"],
                bio=form.cleaned_data["bio"],
                is_active=True,
            )
            # Nepal clinic default: Sunday (6) through Friday (4) working, Saturday (5) off
            default_days = [6, 0, 1, 2, 3, 4]
            for day in default_days:
                Availability.objects.create(
                    doctor=doctor,
                    day_of_week=day,
                    start_time=time(9, 0),
                    end_time=time(13, 0),
                    slot_duration_minutes=30,
                    is_active=True,
                )
        messages.success(request, f"Doctor account created for {user.full_name} (Sun–Fri 09:00–13:00, Saturday off).")
        return redirect("accounts:admin_users")
    return render(request, "accounts/admin_create_doctor.html", {"form": form})


@role_required(User.Role.ADMIN)
def admin_edit_user(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    form = AdminEditUserForm(request.POST or None, instance=target)
    if request.method == "POST" and form.is_valid():
        if target.pk == request.user.pk and not form.cleaned_data["is_active"]:
            messages.error(request, "You cannot deactivate your own admin account.")
        else:
            form.save()
            messages.success(request, f"Updated account for {target.full_name}.")
            return redirect("accounts:admin_users")
    return render(request, "accounts/admin_edit_user.html", {"form": form, "target_user": target})
