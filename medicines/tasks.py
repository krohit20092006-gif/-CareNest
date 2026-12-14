from celery import shared_task
from . import engine


@shared_task
def process_reminders_task():
    return engine.process_reminders()


@shared_task
def refill_check_task():
    return engine.check_refills()
