import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.models.plan import Plan
from app.models.payment import Payment, PaymentStatus
from app.integrations.razorpay_client import create_order, verify_payment_signature, verify_webhook_signature
from app.schemas.payment import CreateOrderRequest, CreateOrderResponse, VerifyPaymentRequest
from app.services.subscription_service import activate_subscription

router = APIRouter(prefix="/payments", tags=["payments"])
logger = logging.getLogger(__name__)


@router.post("/create-order", response_model=CreateOrderResponse)
async def create_payment_order(
    data: CreateOrderRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    plan = await db.get(Plan, data.plan_id)
    if not plan or not plan.is_active:
        raise HTTPException(status_code=404, detail="Plan not found")

    order = create_order(plan.price, receipt=f"user_{user.id}_plan_{plan.id}")
    payment = Payment(
        user_id=user.id,
        amount=plan.price,
        razorpay_order_id=order["id"],
        status=PaymentStatus.PENDING,
    )
    db.add(payment)
    await db.commit()

    return CreateOrderResponse(
        order_id=order["id"],
        amount=order["amount"],
        currency=order["currency"],
        key_id=settings.RAZORPAY_KEY_ID,
    )


@router.post("/verify")
async def verify_payment(
    data: VerifyPaymentRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not verify_payment_signature(data.razorpay_order_id, data.razorpay_payment_id, data.razorpay_signature):
        raise HTTPException(status_code=400, detail="Invalid payment signature")

    result = await db.execute(select(Payment).where(Payment.razorpay_order_id == data.razorpay_order_id))
    payment = result.scalar_one_or_none()
    if not payment or payment.user_id != user.id:
        raise HTTPException(status_code=404, detail="Order not found")

    payment.razorpay_payment_id = data.razorpay_payment_id
    plan = await db.get(Plan, data.plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    sub = await activate_subscription(db, user, plan, payment)
    return {"subscription_id": sub.id, "status": sub.status, "end_date": sub.end_date}


@router.post("/webhook", include_in_schema=False)
async def razorpay_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")

    if not verify_webhook_signature(body, signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    payload = await request.json()
    event = payload.get("event")

    if event == "payment.captured":
        payment_entity = payload["payload"]["payment"]["entity"]
        result = await db.execute(
            select(Payment).where(Payment.razorpay_order_id == payment_entity.get("order_id"))
        )
        payment = result.scalar_one_or_none()
        if payment and payment.status == PaymentStatus.PENDING:
            payment.razorpay_payment_id = payment_entity.get("id")
            logger.info("Webhook: payment captured %s", payment_entity.get("id"))

    elif event == "payment.failed":
        payment_entity = payload["payload"]["payment"]["entity"]
        result = await db.execute(
            select(Payment).where(Payment.razorpay_order_id == payment_entity.get("order_id"))
        )
        payment = result.scalar_one_or_none()
        if payment:
            payment.status = PaymentStatus.FAILED

    await db.commit()
    return {"status": "ok"}
