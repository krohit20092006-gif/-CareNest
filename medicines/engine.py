"""Reminder, escalation, refill and adherence logic.

Runs from a background process (Celery beat OR `manage.py run_scheduler`) -
it never depends on an open browser tab.
"""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from families.utils import family_admins
from notifications.models import notify
from .models import Medicine, ReminderLog


def _aware(d, hhmm):
    h, m = [int(x) for x in hhmm.split(":")]
    return timezone.make_aware(datetime.combine(d, time(h, m)))


def generate_doses(now=None):
    """Create today's dose records (one per medicine per scheduled time)."""
    now = now or timezone.now()
    today = timezone.localdate(now)
    created = 0
    meds = Medicine.objects.filter(is_active=True, start_date__lte=today, end_date__gte=today).select_related("patient")
    for med in meds:
        if med.frequency == "weekly" and today.weekday() not in med.weekday_list:
            continue
        for t in med.time_list:
            sched = _aware(today, t)
            if sched < med.created_at - timedelta(minutes=1):
                continue  # dose slot was before the medicine was added
            _, was_new = ReminderLog.objects.get_or_create(
                medicine=med, scheduled_at=sched, defaults={"patient": med.patient, "family": med.family})
            created += was_new
    return created


def _recipients(log):
    """Notify the patient (if logged in), Family Head and logged-in caregivers."""
    users = [log.family.head]
    if log.patient.user_id:
        users.append(log.patient.user)
    users.extend(family_admins(log.family))
    return list({u.pk: u for u in users}.values())


def process_reminders(now=None):
    """1st reminder at time, 2nd +2 min, 3rd urgent +2 min, then notify Family Head."""
    now = now or timezone.now()
    gap = timedelta(seconds=settings.REMINDER_GAP_SECONDS)
    generate_doses(now)
    sent = 0
    due = ReminderLog.objects.filter(response="pending", scheduled_at__lte=now, escalation_level__lt=4) \
        .select_related("medicine", "patient", "family", "patient__user", "family__head")
    for log in due:
        lvl = log.escalation_level
        if lvl == 0:
            new, ok = 1, True
        elif lvl in (1, 2):
            new, ok = lvl + 1, now >= log.last_reminded_at + gap
        else:
            new, ok = 4, now >= log.last_reminded_at + gap
        if not ok:
            continue
        # compare-and-swap so two workers can never send the same reminder twice
        changed = ReminderLog.objects.filter(pk=log.pk, escalation_level=lvl, response="pending") \
            .update(escalation_level=new, last_reminded_at=now)
        if not changed:
            continue
        med, local = log.medicine, timezone.localtime(log.scheduled_at).strftime("%I:%M %p").lstrip("0")
        if new in (1, 2, 3):
            title = ["Medicine Reminder", "Reminder again", "URGENT: Medicine Reminder"][new - 1]
            for u in _recipients(log):
                notify(u, "reminder", title, f"Take {med.name} {med.dosage} at {local}.", f"rem:{log.pk}:{new}:{u.pk}")
                sent += 1
        else:
            ReminderLog.objects.filter(pk=log.pk, response="pending").update(response="missed")
            head = log.family.head
            notify(head, "missed", "Missed Medicine",
                   f"{log.patient.name} did not respond for {med.name} {med.dosage} ({local}).",
                   f"miss:{log.pk}:{head.pk}")
            sent += 1
    return sent


def respond(log, response, now=None):
    """Save the patient's answer and stop all further escalation."""
    now = now or timezone.now()
    if response not in ("taken", "not_taken"):
        raise ValueError("bad response")
    log.response, log.responded_at = response, now
    if log.escalation_level < 4:
        log.escalation_level = 4
    log.save(update_fields=["response", "responded_at", "escalation_level", "updated_at"])
    if response == "not_taken":
        head = log.family.head
        notify(head, "missed", "Medicine not taken",
               f"{log.patient.name} marked {log.medicine.name} as NOT taken.", f"nt:{log.pk}:{head.pk}")
    return log


def check_refills(today=None):
    """Notify the Family Head when a medicine finishes within 3 days (no duplicates)."""
    today = today or timezone.localdate()
    limit = today + timedelta(days=settings.REFILL_DAYS_BEFORE)
    made = 0
    for med in Medicine.objects.filter(is_active=True, end_date__gte=today, end_date__lte=limit).select_related("family__head", "patient"):
        n = notify(med.family.head, "refill", "Refill Alert",
                   f"{med.name} for {med.patient.name} will finish on {med.end_date:%d %b %Y}.",
                   f"refill:{med.pk}:{med.end_date}")
        made += bool(n)
    return made


def refill_status(med, today=None):
    from notifications.models import Notification
    today = today or timezone.localdate()
    left = (med.end_date - today).days
    sent = Notification.objects.filter(user=med.family.head, dedupe_key=f"refill:{med.pk}:{med.end_date}").exists()
    if left < 0:
        return "Completed"
    return "Alert sent" if sent else ("Refill due soon" if left <= settings.REFILL_DAYS_BEFORE else "OK")


# ---------------- Adherence ----------------
def adherence(logs, now=None):
    """Compliance % = taken / due * 100. Future doses are never counted as missed."""
    now = now or timezone.now()
    total = logs.count()
    taken = logs.filter(response="taken").count()
    bad = logs.filter(Q(response="missed") | Q(response="not_taken")).count()
    pending = logs.filter(response="pending").count()
    due = logs.filter(scheduled_at__lte=now).count()
    pct = round(taken * 100 / due) if due else 0
    return {"total": total, "taken": taken, "missed": bad, "pending": pending, "due": due, "compliance": pct}


def daily_series(logs, start, days, now=None):
    now = now or timezone.now()
    labels, taken, missed = [], [], []
    for i in range(days):
        d = start + timedelta(days=i)
        day_logs = [l for l in logs if timezone.localdate(l.scheduled_at) == d and l.scheduled_at <= now]
        labels.append(d.strftime("%a") if days <= 7 else d.strftime("%d %b"))
        taken.append(sum(1 for l in day_logs if l.response == "taken"))
        missed.append(sum(1 for l in day_logs if l.response in ("missed", "not_taken")))
    return labels, taken, missed
