from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models import Subscription, SubscriptionStatus, Plan, Payment, PaymentStatus, User
from app.workers.tasks import grant_access_task


async def activate_subscription(
    db: AsyncSession, user: User, plan: Plan, payment: Payment
) -> Subscription:
    now = datetime.now(timezone.utc)
    sub = Subscription(
        user_id=user.id,
        plan_id=plan.id,
        start_date=now,
        end_date=now + timedelta(days=plan.duration_days),
        status=SubscriptionStatus.ACTIVE,
    )
    db.add(sub)
    await db.flush()

    payment.subscription_id = sub.id
    payment.status = PaymentStatus.CAPTURED
    await db.commit()
    await db.refresh(sub)

    grant_access_task.delay(user.id, sub.id)
    return sub


async def get_active_subscription(db: AsyncSession, user_id: int) -> Subscription | None:
    result = await db.execute(
        select(Subscription)
        .where(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE,
        )
        .order_by(Subscription.end_date.desc())
    )
    return result.scalar_one_or_none()
