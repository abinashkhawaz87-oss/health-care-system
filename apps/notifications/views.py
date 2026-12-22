from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.notifications.models import Notification


@login_required
def notification_list(request):
    items = request.user.notifications.all().order_by("-created_at")[:100]
    unread_count = request.user.notifications.filter(is_read=False).count()
    return render(
        request,
        "notifications/list.html",
        {"notifications": items, "unread_count": unread_count},
    )


@require_POST
@login_required
def mark_read(request, notification_id):
    note = get_object_or_404(Notification, pk=notification_id, user=request.user)
    note.is_read = True
    note.save(update_fields=["is_read"])
    if note.link and note.link.startswith("/"):
        return redirect(note.link)
    return redirect("notifications:list")


@require_POST
@login_required
def mark_all_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    messages.success(request, "All notifications marked as read.")
    return redirect("notifications:list")
