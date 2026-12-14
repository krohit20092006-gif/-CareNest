import re
from datetime import datetime, timedelta

from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_POST

from accounts.decorators import head_required, profile_required
from families.utils import get_context, render_app, validate_image, visible_patients
from notifications.models import Notification, SOSAlert, audit
from . import engine
from .models import Medicine, ReminderLog

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _today_range(now=None):
    now = now or timezone.now()
    d = timezone.localdate(now)
    start = timezone.make_aware(datetime.combine(d, datetime.min.time()))
    return start, start + timedelta(days=1)


def _logs_for(ctx, patient_id=None):
    pats = visible_patients(ctx)
    qs = ReminderLog.objects.filter(patient__in=pats, family=ctx["family"])
    if patient_id:
        qs = qs.filter(patient_id=patient_id)
    return qs


@profile_required
def dashboard(request):
    ctx = get_context(request.user)
    engine.generate_doses()
    now = timezone.now()
    start, end = _today_range(now)
    hour = timezone.localtime(now).hour
    greeting = "Good Morning" if hour < 12 else ("Good Afternoon" if hour < 17 else "Good Evening")
    if ctx["role"] == "patient":
        doses = _logs_for(ctx).filter(scheduled_at__gte=start, scheduled_at__lt=end).select_related("medicine")
        return render_app(request, "patient/dashboard.html", "dashboard", doses=doses, greeting=greeting,
                          first_name=ctx["profile"].full_name.split()[0])
    today = _logs_for(ctx).filter(scheduled_at__gte=start, scheduled_at__lt=end)
    month = engine.adherence(_logs_for(ctx).filter(scheduled_at__gte=now - timedelta(days=30)), now)
    stats = {
        "members": ctx["family"].members.count(),
        "today": today.count(),
        "taken": today.filter(response="taken").count(),
        "missed": today.filter(response__in=["missed", "not_taken"]).count(),
        "pending": today.filter(response="pending").count(),
        "refills": Medicine.objects.filter(family=ctx["family"], is_active=True,
                                           end_date__gte=timezone.localdate(),
                                           end_date__lte=timezone.localdate() + timedelta(days=3)).count(),
        "sos": SOSAlert.objects.filter(family=ctx["family"], status="active").count(),
    }
    notes = Notification.objects.filter(user=request.user)[:4]
    members = ctx["family"].members.all()[:5]
    return render_app(request, "admin_dashboard/dashboard.html", "dashboard", stats=stats, month=month,
                      notes=notes, members=members, greeting=greeting)


@profile_required
def medicines_page(request):
    ctx = get_context(request.user)
    pats = visible_patients(ctx)
    meds = Medicine.objects.filter(family=ctx["family"], patient__in=pats).select_related("patient")
    return render_app(request, "medicines/list.html", "medicines", meds=meds,
                      patients=ctx["family"].members.all() if ctx["can_manage"] else [],
                      today=timezone.localdate())


@profile_required
def history_page(request):
    ctx = get_context(request.user)
    g = request.GET
    logs = _logs_for(ctx, g.get("patient") or None).select_related("medicine", "patient")
    d1, d2 = parse_date(g.get("from", "") or ""), parse_date(g.get("to", "") or "")
    if d1:
        logs = logs.filter(scheduled_at__gte=timezone.make_aware(datetime.combine(d1, datetime.min.time())))
    if d2:
        logs = logs.filter(scheduled_at__lt=timezone.make_aware(datetime.combine(d2 + timedelta(days=1), datetime.min.time())))
    if g.get("status") in ("taken", "not_taken", "missed", "pending"):
        logs = logs.filter(response=g["status"])
    logs = logs.filter(scheduled_at__lte=timezone.now() + timedelta(days=1)).order_by("-scheduled_at")[:300]
    return render_app(request, "medicines/history.html", "history", logs=logs, patients=visible_patients(ctx),
                      f=g)


@profile_required
def refills_page(request):
    ctx = get_context(request.user)
    today = timezone.localdate()
    meds = Medicine.objects.filter(family=ctx["family"], patient__in=visible_patients(ctx),
                                   end_date__lte=today + timedelta(days=14)).select_related("patient", "family__head")
    rows = [{"med": m, "left": (m.end_date - today).days, "status": engine.refill_status(m, today)} for m in meds if m.is_active]
    rows.sort(key=lambda r: r["left"])
    return render_app(request, "medicines/refills.html", "refills", rows=rows)


@profile_required
def adherence_page(request):
    ctx = get_context(request.user)
    return render_app(request, "reports/adherence.html", "adherence", patients=visible_patients(ctx))


@profile_required
def reports_page(request):
    ctx = get_context(request.user)
    now = timezone.now()
    rows = []
    for p in visible_patients(ctx):
        base = ReminderLog.objects.filter(patient=p)
        rows.append({"patient": p, "week": engine.adherence(base.filter(scheduled_at__gte=now - timedelta(days=7)), now),
                     "month": engine.adherence(base.filter(scheduled_at__gte=now - timedelta(days=30)), now)})
    return render_app(request, "reports/reports.html", "reports", rows=rows)


# ------------------------------ APIs ------------------------------
@require_GET
@profile_required
def reports_api(request):
    ctx = get_context(request.user)
    rng = request.GET.get("range", "week")
    now = timezone.now()
    today = timezone.localdate(now)
    pid = request.GET.get("patient") or None
    days = {"day": 1, "week": 7, "month": 30}.get(rng, 7)
    start_d = today - timedelta(days=days - 1)
    start = timezone.make_aware(datetime.combine(start_d, datetime.min.time()))
    logs = _logs_for(ctx, pid).filter(scheduled_at__gte=start, scheduled_at__lte=now + timedelta(days=1))
    items = list(logs)
    if rng == "day":
        by = {}
        for l in items:
            if l.scheduled_at > now:
                continue
            k = timezone.localtime(l.scheduled_at).strftime("%H:%M")
            t, m = by.get(k, (0, 0))
            by[k] = (t + (l.response == "taken"), m + (l.response in ("missed", "not_taken")))
        labels = sorted(by)
        taken, missed = [by[k][0] for k in labels], [by[k][1] for k in labels]
    else:
        labels, taken, missed = engine.daily_series(items, start_d, days, now)
    trend_labels, trend = [], []
    for w in range(3, -1, -1):
        e = now - timedelta(days=7 * w)
        s = e - timedelta(days=7)
        a = engine.adherence(_logs_for(ctx, pid).filter(scheduled_at__gt=s, scheduled_at__lte=e), e)
        trend_labels.append("This week" if w == 0 else f"{w} wk ago")
        trend.append(a["compliance"])
    summary = engine.adherence(logs, now)
    return JsonResponse({"ok": True, "labels": labels, "taken": taken, "missed": missed, "summary": summary,
                         "trend": {"labels": trend_labels, "values": trend}})


@require_POST
@profile_required
def respond_api(request, pk):
    ctx = get_context(request.user)
    log = get_object_or_404(ReminderLog, pk=pk, family=ctx["family"])
    is_patient = ctx["role"] == "patient" and ctx["member"] and log.patient_id == ctx["member"].id
    is_family_caregiver = ctx["role"] == "caregiver" and ctx["member"] and ctx["member"].family_id == log.family_id
    allowed = bool(is_patient or ctx["can_manage"] or is_family_caregiver)
    if not allowed:
        return JsonResponse({"ok": False, "error": "You cannot answer this reminder."}, status=403)
    resp = request.POST.get("response")
    if resp not in ("taken", "not_taken"):
        return JsonResponse({"ok": False, "error": "Invalid response."}, status=400)
    if log.response != "pending":
        return JsonResponse({"ok": False, "error": "This dose was already recorded."}, status=409)
    engine.respond(log, resp)
    audit(request, "dose_" + resp, f"log {log.pk}")
    return JsonResponse({"ok": True, "status": resp})


@require_POST
@head_required
def save_medicine(request, pk=None):
    fam = request.cn["family"]
    p = request.POST
    med = get_object_or_404(Medicine, pk=pk, family=fam) if pk else None
    try:
        name, dosage = p.get("name", "").strip(), p.get("dosage", "").strip()
        if not name or not dosage:
            raise ValidationError("Medicine name and dosage are required.")
        patient = fam.members.filter(pk=p.get("patient") or 0).first()
        if not patient:
            raise ValidationError("Choose a patient from your family.")
        mtype = p.get("medicine_type", "tablet")
        if mtype not in dict(Medicine.TYPES):
            raise ValidationError("Choose a valid medicine type.")
        freq = p.get("frequency", "daily")
        if freq not in dict(Medicine.FREQ):
            raise ValidationError("Choose a valid frequency.")
        times = sorted({t for t in p.getlist("times") if t})
        if not times or any(not TIME_RE.match(t) for t in times):
            raise ValidationError("Add at least one valid dose time.")
        if freq == "twice_daily" and len(times) < 2:
            raise ValidationError("Twice daily needs two dose times.")
        wd = sorted({int(d) for d in p.getlist("weekdays") if d.isdigit() and 0 <= int(d) <= 6})
        if freq == "weekly" and not wd:
            raise ValidationError("Choose at least one weekday.")
        start = parse_date(p.get("start_date", "") or "")
        if not start:
            raise ValidationError("Enter a valid start date.")
        try:
            dur = int(p.get("duration_days", ""))
        except ValueError:
            dur = 0
        if not 1 <= dur <= 3650:
            raise ValidationError("Duration must be between 1 and 3650 days.")
        photo = request.FILES.get("photo")
        if photo:
            validate_image(photo)
    except ValidationError as e:
        return JsonResponse({"ok": False, "error": e.messages[0]}, status=400)
    med = med or Medicine(family=fam)
    med.patient, med.name, med.dosage, med.medicine_type, med.frequency = patient, name, dosage, mtype, freq
    med.times, med.weekdays = ",".join(times), ",".join(map(str, wd)) if freq == "weekly" else ""
    med.start_date, med.duration_days = start, dur
    med.instructions = p.get("instructions", "").strip()[:200]
    if photo:
        med.photo = photo
    med.save()
    # drop stale future doses, then re-create from the new schedule
    ReminderLog.objects.filter(medicine=med, response="pending", escalation_level=0, scheduled_at__gt=timezone.now()).delete()
    engine.generate_doses()
    audit(request, "medicine_saved", med.name)
    return JsonResponse({"ok": True, "end_date": med.end_date.isoformat()})


@require_POST
@head_required
def toggle_medicine(request, pk):
    med = get_object_or_404(Medicine, pk=pk, family=request.cn["family"])
    med.is_active = not med.is_active
    med.save()
    if not med.is_active:
        ReminderLog.objects.filter(medicine=med, response="pending", escalation_level=0, scheduled_at__gt=timezone.now()).delete()
    audit(request, "medicine_toggled", f"{med.name} -> {med.is_active}")
    return JsonResponse({"ok": True, "active": med.is_active})


@require_POST
@head_required
def delete_medicine(request, pk):
    med = get_object_or_404(Medicine, pk=pk, family=request.cn["family"])
    audit(request, "medicine_deleted", med.name)
    med.delete()
    return JsonResponse({"ok": True})
