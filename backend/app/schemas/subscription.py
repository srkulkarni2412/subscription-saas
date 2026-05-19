from datetime import datetime
from pydantic import BaseModel

from app.models.subscription import SubscriptionStatus


class SubscriptionResponse(BaseModel):
    id: int
    plan_id: int
    start_date: datetime
    end_date: datetime
    status: SubscriptionStatus

    model_config = {"from_attributes": True}
