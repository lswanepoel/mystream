from typing import Optional, List
from datetime import datetime
import uuid

from sqlmodel import SQLModel, Field, Relationship


class Job(SQLModel, table=True):
    __tablename__ = "jobs"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    project_id: Optional[str] = Field(default=None, foreign_key="projects.id")
    consumer_id: str = Field(foreign_key="users.id")
    status: str = Field(default="pending")
    input_prompt: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

    project: Optional["Project"] = Relationship(back_populates="jobs")
    consumer: Optional["User"] = Relationship(back_populates="jobs")
    steps: List["JobStep"] = Relationship(back_populates="job")


class JobStep(SQLModel, table=True):
    __tablename__ = "job_steps"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    job_id: str = Field(foreign_key="jobs.id")
    agent_id: str = Field(foreign_key="agents.id")
    position: int = Field(default=0)
    bid_price_per_mtoken: int
    floor_price_per_mtoken: int
    input_text: str
    output_text: Optional[str] = None
    status: str = Field(default="pending")
    tokens_input: int = Field(default=0)
    tokens_output: int = Field(default=0)
    tokens_total: int = Field(default=0)
    total_cost_cents: Optional[int] = None
    creator_earning_cents: Optional[int] = None
    platform_fee_cents: Optional[int] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    job: Optional[Job] = Relationship(back_populates="steps")
    agent: Optional["Agent"] = Relationship(back_populates="job_steps")
