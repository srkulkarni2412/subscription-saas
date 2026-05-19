from datetime import timedelta, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.deps import get_admin_user
from app.models.user import User
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.payment import Payment, PaymentStatus

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users")
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_admin_user),
):
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return [
        {"id": u.id, "name": u.name, "email": u.email, "is_active": u.is_active, "created_at": u.created_at}
        for u in result.scalars().all()
    ]


@router.patch("/users/{user_id}/toggle-active")
async def toggle_user_active(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_admin_user),
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = not user.is_active
    await db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.get("/subscriptions")
async def list_subscriptions(
    status: SubscriptionStatus | None = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_admin_user),
):
    query = select(Subscription).order_by(Subscription.created_at.desc())
    if status:
        query = query.where(Subscription.status == status)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/subscriptions/{sub_id}/extend")
async def extend_subscription(
    sub_id: int,
    days: int = Query(default=30, ge=1),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_admin_user),
):
    sub = await db.get(Subscription, sub_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    sub.end_date = sub.end_date + timedelta(days=days)
    if sub.status == SubscriptionStatus.EXPIRED:
        sub.status = SubscriptionStatus.ACTIVE
    await db.commit()
    return {"id": sub.id, "end_date": sub.end_date, "status": sub.status}


@router.get("/stats")
async def dashboard_stats(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_admin_user),
):
    active_subs = await db.scalar(
        select(func.count(Subscription.id)).where(Subscription.status == SubscriptionStatus.ACTIVE)
    )
    total_revenue = await db.scalar(
        select(func.sum(Payment.amount)).where(Payment.status == PaymentStatus.CAPTURED)
    )
    total_users = await db.scalar(select(func.count(User.id)))
    return {
        "active_subscriptions": active_subs or 0,
        "total_revenue": float(total_revenue or 0),
        "total_users": total_users or 0,
    }
