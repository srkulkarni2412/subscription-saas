import asyncio
import logging
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Subscription, SubscriptionStatus, User
from app.integrations import telegram, email as email_integration
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)
_engine = create_engine(settings.SYNC_DATABASE_URL)


@celery_app.task(name="app.workers.tasks.expire_subscriptions")
def expire_subscriptions():
    now = datetime.now(timezone.utc)
    with Session(_engine) as db:
        expired = db.execute(
            select(Subscription)
            .where(
                Subscription.end_date <= now,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        ).scalars().all()

        for sub in expired:
            sub.status = SubscriptionStatus.EXPIRED
            user = db.get(User, sub.user_id)
            if not user:
                continue
            if user.telegram_user_id and settings.TELEGRAM_GROUP_CHAT_ID:
                asyncio.run(telegram.remove_user(settings.TELEGRAM_GROUP_CHAT_ID, user.telegram_user_id))
            email_integration.send_email(
                user.email,
                "Your subscription has expired",
                f"<p>Hi {user.name}, your subscription expired. "
                f"<a href='{settings.FRONTEND_URL}/plans'>Renew here</a>.</p>",
            )
            logger.info("Expired subscription %d for user %d", sub.id, user.id)

        db.commit()
    logger.info("Processed %d expired subscriptions", len(expired))


@celery_app.task(name="app.workers.tasks.send_renewal_reminders")
def send_renewal_reminders():
    now = datetime.now(timezone.utc)
    window_end = now + timedelta(days=3)
    with Session(_engine) as db:
        subs = db.execute(
            select(Subscription)
            .where(
                Subscription.end_date > now,
                Subscription.end_date <= window_end,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        ).scalars().all()

        for sub in subs:
            user = db.get(User, sub.user_id)
            if not user:
                continue
            days_left = max(0, (sub.end_date - now).days)
            email_integration.send_email(
                user.email,
                f"Your subscription expires in {days_left} day(s)",
                f"<p>Hi {user.name}, your subscription expires on {sub.end_date.date()}. "
                f"<a href='{settings.FRONTEND_URL}/plans'>Renew here</a>.</p>",
            )

    logger.info("Sent %d renewal reminders", len(subs))


@celery_app.task(name="app.workers.tasks.grant_access_task")
def grant_access_task(user_id: int, subscription_id: int):
    with Session(_engine) as db:
        user = db.get(User, user_id)
        if not user or not user.telegram_user_id or not settings.TELEGRAM_GROUP_CHAT_ID:
            return
        invite_link = asyncio.run(
            telegram.invite_user(settings.TELEGRAM_GROUP_CHAT_ID, user.telegram_user_id)
        )
        if invite_link:
            asyncio.run(
                telegram.send_message(
                    user.telegram_user_id,
                    f"Your subscription is active! Join the group: {invite_link}",
                )
            )
