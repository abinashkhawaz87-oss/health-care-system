"""Server-side role authorization decorators and login rate-limiting helpers."""
from functools import wraps
import math

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.contrib.auth.views import redirect_to_login


def get_client_ip(request) -> str:
    """Return client IP address from request metadata."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def role_required(*allowed_roles):
    """Ensure the user is authenticated and belongs to one of allowed_roles.

    Anonymous users are redirected to login. Authenticated users without the
    required role receive HTTP 403 Forbidden.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.role not in allowed_roles:
                raise PermissionDenied("You do not have permission to access this page.")
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


def _attempt_cache_key(email: str, ip: str) -> str:
    normalized = (email or "").strip().lower()
    return f"login_attempts:{normalized}:{ip}"


def is_login_locked(email: str, ip: str) -> tuple[bool, int]:
    """Return (is_locked, remaining_minutes)."""
    key = _attempt_cache_key(email, ip)
    data = cache.get(key)
    if not data:
        return False, 0
    if data["count"] >= settings.LOGIN_MAX_ATTEMPTS:
        return True, max(1, math.ceil(settings.LOGIN_LOCKOUT_SECONDS / 60))
    return False, 0


def record_failed_login(email: str, ip: str) -> int:
    """Increment failed login counter and return updated count."""
    key = _attempt_cache_key(email, ip)
    data = cache.get(key) or {"count": 0}
    data["count"] += 1
    cache.set(key, data, timeout=settings.LOGIN_LOCKOUT_SECONDS)
    return data["count"]


def reset_login_attempts(email: str, ip: str) -> None:
    """Clear failed login attempts after a successful login."""
    cache.delete(_attempt_cache_key(email, ip))
