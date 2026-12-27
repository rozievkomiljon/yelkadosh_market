import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("yelkadosh_market")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "scan-expiring-batches-morning": {
        "task": "apps.notifications.tasks.scan_expiring_batches_task",
        "schedule": crontab(hour=8, minute=0),
    },
    "scan-low-stock-morning": {
        "task": "apps.notifications.tasks.scan_low_stock_task",
        "schedule": crontab(hour=8, minute=0),
    },
    "scan-nasiya-due-morning": {
        "task": "apps.notifications.tasks.scan_nasiya_due_task",
        "schedule": crontab(hour=9, minute=0),
    },
    "send-nightly-digest": {
        "task": "apps.notifications.tasks.send_nightly_digest_task",
        "schedule": crontab(hour=23, minute=5),
    },
}
app.conf.timezone = os.getenv("TIME_ZONE", "Asia/Tashkent")
