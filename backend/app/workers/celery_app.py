from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "subscription_saas",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.tasks"],
)

celery_app.conf.beat_schedule = {
    "expire-subscriptions-daily": {
        "task": "app.workers.tasks.expire_subscriptions",
        "schedule": crontab(hour=0, minute=0),
    },
    "send-renewal-reminders-daily": {
        "task": "app.workers.tasks.send_renewal_reminders",
        "schedule": crontab(hour=9, minute=0),
    },
}
celery_app.conf.timezone = "Asia/Kolkata"
