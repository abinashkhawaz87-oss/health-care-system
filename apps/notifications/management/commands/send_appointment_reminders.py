"""Management command to send each next-day appointment reminder exactly once."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.notifications.services import send_reminder_email_and_notification


class Command(BaseCommand):
    help = "Send next-day email and in-app reminders for Confirmed appointments (once per appointment)."

    def handle(self, *args, **options):
        tomorrow = timezone.localdate() + timedelta(days=1)
        candidates = (
            Appointment.objects.select_related("patient__user", "doctor__user", "doctor__department")
            .filter(
                appointment_date=tomorrow,
                status=Appointment.Status.CONFIRMED,
                reminder_sent_at__isnull=True,
            )
            .order_by("start_time")
        )

        sent_count = 0
        failed_count = 0

        for appt in candidates:
            with transaction.atomic():
                # Re-fetch with lock to avoid duplicate sends if two workers run simultaneously
                locked = (
                    Appointment.objects.select_for_update()
                    .select_related("patient__user", "doctor__user", "doctor__department")
                    .get(pk=appt.pk)
                )
                if locked.reminder_sent_at is not None or locked.status != Appointment.Status.CONFIRMED:
                    continue
                if send_reminder_email_and_notification(locked):
                    locked.reminder_sent_at = timezone.now()
                    locked.save(update_fields=["reminder_sent_at"])
                    sent_count += 1
                else:
                    failed_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Reminder run for {tomorrow}: {sent_count} sent, {failed_count} failed."
            )
        )
