from datetime import timedelta
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, Client, override_settings
from django.utils import timezone

from accounts.models import OTPVerification
from families.models import Family, FamilyMember
from medicines import engine
from medicines.models import Medicine, ReminderLog
from notifications.models import Notification, SOSAlert


def login(client, mobile):
    client.post("/api/otp/send/", {"mobile": mobile}, content_type="application/json")
    return client.post("/api/otp/verify/", {"otp": "123456"}, content_type="application/json")


class Base(TestCase):
    def setUp(self):
        call_command("seed_demo", verbosity=0)
        self.fam = Family.objects.get()
        self.head = User.objects.get(username="9000000001")
        self.rohit_m = FamilyMember.objects.get(name="Rohit Kumar")


class AuthTests(TestCase):
    def test_otp_flow_and_hash(self):
        c = Client()
        r = c.post("/api/otp/send/", {"mobile": "9111111111"}, content_type="application/json")
        self.assertTrue(r.json()["ok"]); self.assertNotIn("123456", r.content.decode())
        self.assertNotEqual(OTPVerification.objects.get().code_hash, "123456")
        bad = c.post("/api/otp/verify/", {"otp": "000000"}, content_type="application/json")
        self.assertEqual(bad.status_code, 400)
        ok = c.post("/api/otp/verify/", {"otp": "123456"}, content_type="application/json").json()
        self.assertEqual(ok["next"], "/profile-setup/")

    def test_resend_rate_limit(self):
        c = Client()
        c.post("/api/otp/send/", {"mobile": "9111111112"}, content_type="application/json")
        r = c.post("/api/otp/send/", {"mobile": "9111111112"}, content_type="application/json")
        self.assertEqual(r.status_code, 429)

    def test_otp_expiry(self):
        c = Client()
        c.post("/api/otp/send/", {"mobile": "9111111113"}, content_type="application/json")
        OTPVerification.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        r = c.post("/api/otp/verify/", {"otp": "123456"}, content_type="application/json")
        self.assertEqual(r.status_code, 400); self.assertTrue(r.json().get("expired"))

    def test_profile_setup_creates_family(self):
        c = Client(); login(c, "9222222222")
        r = c.post("/profile-setup/", {"full_name": "New Head", "dob": "1980-01-01", "gender": "male", "role": "admin"})
        self.assertTrue(r.json()["ok"]); self.assertEqual(Family.objects.count(), 1)

    def test_protected_routes(self):
        self.assertEqual(Client().get("/dashboard/").status_code, 302)
        self.assertEqual(Client().post("/api/sos/").status_code, 401)


class PermissionTests(Base):
    def test_pages_load_for_all_roles(self):
        for mobile in ("9000000001", "9876543210", "9000000003"):
            c = Client(); login(c, mobile)
            for url in ("/dashboard/", "/medicines/", "/history/", "/notifications/", "/profile/", "/settings/", "/sos/", "/family/", "/adherence/", "/reports/", "/refills/", "/alerts/"):
                self.assertEqual(c.get(url).status_code, 200, (mobile, url))

    def test_patient_cannot_manage(self):
        c = Client(); login(c, "9876543210")
        r = c.post("/api/medicines/save/", {"name": "X"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(c.post("/api/family/save/", {"name": "Y"}).status_code, 403)

    def test_cross_family_isolation(self):
        other = Client(); login(other, "9333333333")
        other.post("/profile-setup/", {"full_name": "Other Head", "dob": "1980-01-01", "gender": "male", "role": "admin"})
        med = Medicine.objects.first()
        self.assertEqual(other.post(f"/api/medicines/{med.id}/delete/").status_code, 404)
        log = ReminderLog.objects.first()
        self.assertEqual(other.post(f"/api/doses/{log.id}/respond/", {"response": "taken"}).status_code, 404)


class MedicineTests(Base):
    def test_crud_and_end_date(self):
        c = Client(); login(c, "9000000001")
        data = {"name": "Aspirin", "dosage": "75 mg", "medicine_type": "tablet", "patient": self.rohit_m.id, "frequency": "twice_daily",
                "times": ["08:00", "20:00"], "start_date": "2026-01-01", "duration_days": "10", "instructions": "After food"}
        r = c.post("/api/medicines/save/", data); self.assertTrue(r.json()["ok"], r.content)
        m = Medicine.objects.get(name="Aspirin"); self.assertEqual(m.end_date.isoformat(), "2026-01-10")
        data["name"] = "Aspirin 2"; self.assertTrue(c.post(f"/api/medicines/{m.id}/save/", data).json()["ok"])
        self.assertTrue(c.post(f"/api/medicines/{m.id}/toggle/").json()["ok"] and not Medicine.objects.get(pk=m.pk).is_active)
        self.assertTrue(c.post(f"/api/medicines/{m.id}/delete/").json()["ok"])
        bad = dict(data, duration_days="0"); self.assertEqual(c.post("/api/medicines/save/", bad).status_code, 400)

    def test_respond_stops_escalation(self):
        log = ReminderLog.objects.filter(response="pending").first()
        c = Client(); login(c, "9876543210")
        self.assertTrue(c.post(f"/api/doses/{log.id}/respond/", {"response": "taken"}).json()["ok"])
        log.refresh_from_db(); self.assertEqual(log.response, "taken"); self.assertIsNotNone(log.responded_at)
        self.assertEqual(c.post(f"/api/doses/{log.id}/respond/", {"response": "taken"}).status_code, 409)


class EngineTests(Base):
    def make_due(self):
        Notification.objects.all().delete()
        ReminderLog.objects.filter(response="pending").delete()
        med = Medicine.objects.first()
        now = timezone.now()
        return ReminderLog.objects.create(medicine=med, patient=med.patient, family=med.family, scheduled_at=now - timedelta(seconds=5)), now

    def test_escalation_sequence_and_no_duplicates(self):
        log, now = self.make_due()
        engine.process_reminders(now); log.refresh_from_db(); self.assertEqual(log.escalation_level, 1)
        engine.process_reminders(now); log.refresh_from_db(); self.assertEqual(log.escalation_level, 1)   # no duplicate
        engine.process_reminders(now + timedelta(minutes=2, seconds=1)); log.refresh_from_db(); self.assertEqual(log.escalation_level, 2)
        engine.process_reminders(now + timedelta(minutes=4, seconds=2)); log.refresh_from_db(); self.assertEqual(log.escalation_level, 3)
        titles = list(Notification.objects.filter(user__username="9876543210").values_list("title", flat=True))
        self.assertIn("URGENT: Medicine Reminder", titles)
        engine.process_reminders(now + timedelta(minutes=6, seconds=3)); log.refresh_from_db()
        self.assertEqual(log.response, "missed")
        self.assertTrue(Notification.objects.filter(user=self.head, category="missed").exists())

    def test_response_stops_escalation(self):
        log, now = self.make_due()
        engine.process_reminders(now); engine.respond(log, "taken")
        engine.process_reminders(now + timedelta(minutes=10)); log.refresh_from_db()
        self.assertEqual(log.response, "taken"); self.assertFalse(Notification.objects.filter(user=self.head, category="missed").exists())

    def test_refill_three_days_no_duplicates(self):
        Notification.objects.all().delete()
        med = Medicine.objects.get(name="Amlodipine")
        Medicine.objects.filter(pk=med.pk).update(end_date=timezone.localdate() + timedelta(days=3))
        self.assertEqual(engine.check_refills(), 1); self.assertEqual(engine.check_refills(), 0)
        n = Notification.objects.get(category="refill"); self.assertIn("Amlodipine", n.message)

    def test_adherence_ignores_future(self):
        now = timezone.now(); ReminderLog.objects.all().delete()
        med = Medicine.objects.first()
        mk = lambda dt, r: ReminderLog.objects.create(medicine=med, patient=med.patient, family=med.family, scheduled_at=dt, response=r)
        mk(now - timedelta(hours=3), "taken"); mk(now - timedelta(hours=2), "taken"); mk(now - timedelta(hours=1), "missed"); mk(now + timedelta(hours=3), "pending")
        a = engine.adherence(ReminderLog.objects.all(), now)
        self.assertEqual((a["due"], a["taken"], a["missed"], a["compliance"]), (3, 2, 1, 67))


class SOSTests(Base):
    def test_sos(self):
        c = Client(); login(c, "9876543210")
        r = c.post("/api/sos/", {"lat": "23.2", "lng": "69.6"}).json()
        self.assertTrue(r["ok"]); self.assertEqual(SOSAlert.objects.count(), 1)
        self.assertTrue(Notification.objects.filter(user=self.head, category="sos", message__contains="pressed the SOS").exists())

    def test_reports_api_uses_db(self):
        c = Client(); login(c, "9000000001")
        d = c.get("/api/reports/?range=week").json()
        self.assertEqual(len(d["labels"]), 7); self.assertGreater(d["summary"]["total"], 0)
