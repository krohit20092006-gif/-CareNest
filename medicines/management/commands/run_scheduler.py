import time
from django.core.management.base import BaseCommand
from django.utils import timezone
from medicines import engine


class Command(BaseCommand):
    help = "Built-in background scheduler (no Redis needed). Sends reminders, escalates, checks refills."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run a single cycle and exit")

    def handle(self, *args, **opts):
        self.stdout.write(self.style.SUCCESS("CareNest scheduler started. Press Ctrl+C to stop."))
        last_refill_day = None
        while True:
            now = timezone.now()
            sent = engine.process_reminders(now)
            today = timezone.localdate(now)
            if last_refill_day != today:
                engine.check_refills(today)
                last_refill_day = today
            if sent:
                self.stdout.write(f"{timezone.localtime(now):%H:%M:%S} sent {sent} notification(s)")
            if opts["once"]:
                break
            time.sleep(20)
