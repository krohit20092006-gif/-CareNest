import random
from datetime import datetime, time, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import UserProfile
from families.models import Family, FamilyInvitation, FamilyMember
from medicines.models import Medicine, ReminderLog
from notifications.models import Notification, notify


class Command(BaseCommand):
    help = "Create demo family, medicines and history (Demo Mode only)."

    def handle(self, *a, **o):
        if User.objects.filter(username="9000000001").exists():
            self.stdout.write("Demo data already exists."); return
        def mk(mobile, name, role, g, dob):
            u = User.objects.create(username=mobile); u.set_unusable_password(); u.save()
            UserProfile.objects.create(user=u, full_name=name, mobile=mobile, role=role, gender=g, dob=dob)
            return u
        head = mk("9000000001", "Anil Kumar", "admin", "male", "1975-04-12")
        rohit = mk("9876543210", "Rohit Kumar", "patient", "male", "1948-08-03")
        care = mk("9000000003", "Meena Kumar", "caregiver", "female", "1978-02-20")
        fam = Family.objects.create(name="Kumar Family", head=head)
        FamilyMember.objects.create(family=fam, user=head, name="Anil Kumar", relationship="Self", mobile="9000000001", role="admin", gender="male", invitation_status="self")
        pm = FamilyMember.objects.create(family=fam, user=rohit, name="Rohit Kumar", relationship="Father", mobile="9876543210", role="patient", gender="male", invitation_status="accepted")
        FamilyMember.objects.create(family=fam, user=care, name="Meena Kumar", relationship="Mother", mobile="9000000003", role="caregiver", gender="female", invitation_status="accepted")
        pending = FamilyMember.objects.create(family=fam, name="Sita Devi", relationship="Grandmother", mobile="9000000004", role="patient", invitation_status="pending")
        FamilyInvitation.objects.create(family=fam, member=pending, mobile="9000000004")
        now = timezone.now()
        today = timezone.localdate()
        soon = timezone.localtime(now + timedelta(minutes=40))
        t1 = f"{soon.hour:02d}:{(soon.minute // 5) * 5:02d}" if soon.date() == today else "23:30"
        start = today - timedelta(days=20)
        specs = [("Amlodipine", "5 mg", "capsule", t1, "After breakfast", 25, "daily"),
                 ("Metformin", "500 mg", "tablet", "08:00,20:00", "With food", 60, "twice_daily"),
                 ("Vitamin D3", "60000 IU", "capsule", "07:30", "Once a week", 90, "daily")]
        random.seed(7)
        for name, dose, typ, times, ins, dur, freq in specs:
            m = Medicine.objects.create(family=fam, patient=pm, name=name, dosage=dose, medicine_type=typ, frequency=freq,
                                        times=times, start_date=start, duration_days=dur, instructions=ins)
            Medicine.objects.filter(pk=m.pk).update(created_at=now - timedelta(days=21))
            for d in range(20, -1, -1):
                day = today - timedelta(days=d)
                for t in times.split(","):
                    h, mi = map(int, t.split(":"))
                    sched = timezone.make_aware(datetime.combine(day, time(h, mi)))
                    if d == 0 and sched > now - timedelta(minutes=1):
                        ReminderLog.objects.get_or_create(medicine=m, scheduled_at=sched, defaults={"patient": pm, "family": fam}); continue
                    r = random.random()
                    resp = "taken" if r < .9 else ("missed" if r < .97 else "not_taken")
                    ReminderLog.objects.get_or_create(medicine=m, scheduled_at=sched, defaults={
                        "patient": pm, "family": fam, "response": resp, "escalation_level": 4,
                        "responded_at": sched + timedelta(minutes=random.randint(1, 20)) if resp != "missed" else None})
        notify(head, "reminder", "Medicine Reminder", "Take Amlodipine 5 mg today.")
        notify(head, "refill", "Refill Alert", "Your medicine Amlodipine will finish in 3 days.")
        notify(head, "sos", "SOS Alert", "Rohit has pressed the SOS button.")
        self.stdout.write(self.style.SUCCESS("Demo data created. Admin 9000000001 | Patient 9876543210 | Caregiver 9000000003 | OTP 123456"))
