from decimal import Decimal
from pydantic import BaseModel


class PlanCreate(BaseModel):
    name: str
    description: str | None = None
    duration_days: int
    price: Decimal


class PlanUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    duration_days: int | None = None
    price: Decimal | None = None
    is_active: bool | None = None


class PlanResponse(BaseModel):
    id: int
    name: str
    description: str | None
    duration_days: int
    price: Decimal
    is_active: bool

    model_config = {"from_attributes": True}
