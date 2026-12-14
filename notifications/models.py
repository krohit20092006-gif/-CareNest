from django.contrib.auth.models import User
from django.db import models


class Notification(models.Model):
    CATEGORIES = [("reminder", "Medicine Reminder"), ("missed", "Missed Medicine"), ("refill", "Refill Alert"),
                  ("sos", "SOS Alert"), ("invitation", "Family Invitation"), ("security", "Security Notification")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    category = models.CharField(max_length=12, choices=CATEGORIES)
    title = models.CharField(max_length=140)
    message = models.CharField(max_length=300)
    is_read = models.BooleanField(default=False)
    dedupe_key = models.CharField(max_length=80, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "-created_at"])]
        constraints = [models.UniqueConstraint(fields=["user", "dedupe_key"], name="uniq_notification_dedupe")]


class SOSAlert(models.Model):
    family = models.ForeignKey("families.Family", on_delete=models.CASCADE, related_name="sos_alerts")
    triggered_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sos_sent")
    name = models.CharField(max_length=120)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=10, default="active")  # active / resolved
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class AuditLog(models.Model):
    user = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="audit_logs")
    action = models.CharField(max_length=60)
    detail = models.CharField(max_length=300, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


def audit(request, action, detail=""):
    ip = request.META.get("REMOTE_ADDR") if request else None
    user = request.user if request and request.user.is_authenticated else None
    AuditLog.objects.create(user=user, action=action, detail=detail[:300], ip_address=ip)


def notify(user, category, title, message, key=None):
    """Create a notification; the unique key prevents duplicates."""
    if key and Notification.objects.filter(user=user, dedupe_key=key).exists():
        return None
    note = Notification.objects.create(user=user, category=category, title=title, message=message[:300], dedupe_key=key)
    # Push is best-effort: an unavailable provider must never break medicine scheduling.
    try:
        from .delivery import send_web_push_to_user
        dose_id = None
        if key and key.startswith("rem:"):
            try: dose_id = int(key.split(":")[1])
            except (ValueError, IndexError): pass
        send_web_push_to_user(user, {
            "title": title, "body": message[:180], "category": category,
            "url": "/notifications/", "notification_id": note.pk, "dose_id": dose_id,
        })
    except Exception:
        pass
    return note


class PushSubscription(models.Model):
    """Browser/device Web Push subscription belonging to one signed-in user."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="push_subscriptions")
    endpoint = models.URLField(max_length=1000, unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    user_agent = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

