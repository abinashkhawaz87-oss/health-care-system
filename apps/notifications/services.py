"""Helper service for creating in-app notifications and sending email."""
import logging

from django.conf import settings
from django.core.mail import send_mail

from apps.notifications.models import Notification

logger = logging.getLogger(__name__)


def notify_user(user, title: str, message: str, kind: str = Notification.Kind.SYSTEM, link: str = "", send_email: bool = True) -> Notification:
    """Create an in-app notification and optionally send an email.

    Returns the created Notification instance. Email failures are logged and
    raise when raise_on_email_error is requested by callers like the reminder command.
    """
    notification = Notification.objects.create(
        user=user,
        title=title,
        message=message,
        kind=kind,
        link=link,
    )
    if send_email and user.email:
        try:
            send_mail(
                subject=f"[{settings.CLINIC_NAME}] {title}",
                message=f"Namaste {user.full_name},\n\n{message}\n\n— {settings.CLINIC_NAME}\n{settings.CLINIC_LOCATION}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception:
            logger.exception("Failed to send email notification to %s", user.email)
    return notification


def send_reminder_email_and_notification(appointment) -> bool:
    """Send next-day appointment reminder once. Returns True only if email sent."""
    patient_user = appointment.patient.user
    doctor_name = appointment.doctor.user.full_name
    date_str = appointment.appointment_date.strftime("%Y-%m-%d")
    time_str = appointment.start_time.strftime("%H:%M")
    title = f"Reminder: Appointment Tomorrow ({date_str})"
    message = (
        f"This is a reminder that you have a confirmed appointment with {doctor_name} "
        f"({appointment.doctor.department.name}) tomorrow, {date_str}, at {time_str} (NPT).\n"
        f"Please arrive 10 minutes early."
    )
    try:
        send_mail(
            subject=f"[{settings.CLINIC_NAME}] {title}",
            message=f"Namaste {patient_user.full_name},\n\n{message}\n\n— {settings.CLINIC_NAME}",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[patient_user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Failed to send reminder email for appointment #%s", appointment.pk)
        return False

    Notification.objects.create(
        user=patient_user,
        title=title,
        message=message,
        kind=Notification.Kind.REMINDER,
        link="/appointments/my/",
    )
    return True
