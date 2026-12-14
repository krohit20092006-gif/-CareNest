from django.conf import settings


def carenest(request):
    ctx = {"DEMO_MODE": settings.DEMO_MODE}
    u = getattr(request, "user", None)
    if u and u.is_authenticated:
        from notifications.models import Notification
        ctx["unread_count"] = Notification.objects.filter(user=u, is_read=False).count()
        ctx["profile"] = getattr(u, "profile", None)
    return ctx
