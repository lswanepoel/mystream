from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class TopupRequest(BaseModel):
    amount_dollars: float


class BalanceResponse(BaseModel):
    balance_cents: int
    balance_display: str


class TransactionPublic(BaseModel):
    id: str
    amount_cents: int
    type: str
    reference_id: Optional[str]
    created_at: datetime
