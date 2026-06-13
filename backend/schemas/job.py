from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class JobCreate(BaseModel):
    input_prompt: str
    project_id: Optional[str] = None
    agent_id: Optional[str] = None
    max_bid_per_mtoken: Optional[int] = None


class JobStepPublic(BaseModel):
    id: str
    agent_id: str
    agent_name: Optional[str] = None
    agent_type: Optional[str] = None
    position: int
    bid_price_per_mtoken: int
    input_text: str
    output_text: Optional[str]
    status: str
    tokens_total: int
    total_cost_cents: Optional[int]
    creator_earning_cents: Optional[int]
    platform_fee_cents: Optional[int]
    error_message: Optional[str]


class JobPublic(BaseModel):
    id: str
    project_id: Optional[str]
    consumer_id: str
    status: str
    input_prompt: str
    created_at: datetime
    completed_at: Optional[datetime]
    steps: List[JobStepPublic] = []
    total_cost_cents: Optional[int] = None
