from fastapi import APIRouter

from app.api.v1 import auth, plans, payments, subscriptions, admin

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(plans.router)
router.include_router(payments.router)
router.include_router(subscriptions.router)
router.include_router(admin.router)
