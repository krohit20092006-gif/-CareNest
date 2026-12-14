from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST, require_GET
from django.utils import timezone

from accounts.decorators import profile_required
from families.utils import get_context, render_app
from .models import Notification, SOSAlert, audit, notify
from families.utils import family_admins


@profile_required
def notifications_page(request):
    cat = request.GET.get("category", "")
    qs = Notification.objects.filter(user=request.user)
    if cat in dict(Notification.CATEGORIES):
        qs = qs.filter(category=cat)
    return render_app(request, "notifications/list.html", "notifications", items=qs[:100],
                      categories=Notification.CATEGORIES, current=cat)


@profile_required
def alerts_page(request):
    ctx = get_context(request.user)
    alerts = SOSAlert.objects.filter(family=ctx["family"])
    if ctx["role"] == "patient":
        alerts = alerts.filter(triggered_by=request.user)
    return render_app(request, "notifications/alerts.html", "alerts", alerts=alerts[:50])


@profile_required
def sos_page(request):
    return render_app(request, "patient/sos.html", "sos")


@require_POST
@profile_required
def read_one(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    n.is_read = True
    n.save(update_fields=["is_read", "updated_at"])
    return JsonResponse({"ok": True, "unread": Notification.objects.filter(user=request.user, is_read=False).count()})


@require_POST
@profile_required
def read_all(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({"ok": True, "unread": 0})


@require_GET
@profile_required
def poll(request):
    qs = Notification.objects.filter(user=request.user, is_read=False)
    latest = qs.first()
    return JsonResponse({"ok": True, "unread": qs.count(),
                         "latest": {"id": latest.id, "title": latest.title, "message": latest.message} if latest else None})


@require_POST
@profile_required
def send_sos(request):
    ctx = get_context(request.user)
    lat, lng = request.POST.get("lat"), request.POST.get("lng")
    try:
        lat = float(lat) if lat else None
        lng = float(lng) if lng else None
    except ValueError:
        lat = lng = None
    if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
        lat = lng = None
    name = ctx["profile"].full_name
    alert = SOSAlert.objects.create(family=ctx["family"], triggered_by=request.user, name=name,
                                    latitude=lat, longitude=lng)
    loc = " Location shared." if lat is not None else ""
    n = 0
    for u in family_admins(ctx["family"]):
        if u.pk == request.user.pk:
            continue
        notify(u, "sos", "SOS Alert", f"{name} has pressed the SOS button.{loc}", f"sos:{alert.pk}:{u.pk}")
        n += 1
    audit(request, "sos_sent", f"alert {alert.pk}")
    return JsonResponse({"ok": True, "notified": n, "id": alert.pk})


@require_POST
@profile_required
def resolve_sos(request, pk):
    ctx = get_context(request.user)
    if not ctx["can_manage"] and ctx["role"] != "caregiver":
        return JsonResponse({"ok": False, "error": "Not allowed."}, status=403)
    alert = get_object_or_404(SOSAlert, pk=pk, family=ctx["family"])
    alert.status = "resolved"
    alert.save(update_fields=["status", "updated_at"])
    audit(request, "sos_resolved", str(pk))
    return JsonResponse({"ok": True})


@require_POST
@profile_required
def register_push(request):
    import json
    from .models import PushSubscription
    try:
        data = json.loads(request.body or "{}")
        endpoint = data["endpoint"]
        keys = data["keys"]
        if not endpoint.startswith("https://") or not keys.get("p256dh") or not keys.get("auth"):
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"ok": False, "error": "Invalid push subscription."}, status=400)
    PushSubscription.objects.update_or_create(endpoint=endpoint, defaults={
        "user": request.user, "p256dh": keys["p256dh"], "auth": keys["auth"],
        "user_agent": request.META.get("HTTP_USER_AGENT", "")[:500],
    })
    return JsonResponse({"ok": True})


@require_GET
@profile_required
def vapid_public_key(request):
    from django.conf import settings
    return JsonResponse({"ok": True, "publicKey": settings.WEBPUSH_VAPID_PUBLIC_KEY})


@require_GET
@profile_required
def pending_dose(request):
    from medicines.models import ReminderLog
    from django.utils import timezone
    from families.utils import get_context
    ctx = get_context(request.user)
    qs = ReminderLog.objects.filter(family=ctx["family"], response="pending", scheduled_at__lte=timezone.now()).select_related("medicine", "patient")
    if ctx["role"] == "patient" and ctx["member"]:
        qs = qs.filter(patient=ctx["member"])
    log = qs.order_by("scheduled_at").first()
    if not log:
        return JsonResponse({"ok": True, "dose": None})
    return JsonResponse({"ok": True, "dose": {"id": log.pk, "medicine": log.medicine.name,
        "dosage": log.medicine.dosage, "patient": log.patient.name,
        "time": timezone.localtime(log.scheduled_at).strftime("%I:%M %p").lstrip("0")}})


def service_worker(request):
    from django.http import HttpResponse
    from pathlib import Path
    from django.conf import settings
    path = Path(settings.BASE_DIR) / "static" / "js" / "carenest-sw.js"
    response = HttpResponse(path.read_text(encoding="utf-8"), content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response
