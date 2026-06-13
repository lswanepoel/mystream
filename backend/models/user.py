from typing import Optional, List
from datetime import datetime
import uuid

from sqlmodel import SQLModel, Field, Relationship


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    email: str = Field(unique=True, index=True)
    password_hash: str
    api_key: str = Field(unique=True, index=True)
    role: str = Field(default="both")
    display_name: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    wallet: Optional["Wallet"] = Relationship(back_populates="user")
    agents: List["Agent"] = Relationship(back_populates="contributor")
    projects: List["Project"] = Relationship(back_populates="builder")
    jobs: List["Job"] = Relationship(back_populates="consumer")


class Wallet(SQLModel, table=True):
    __tablename__ = "wallets"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="users.id", unique=True)
    balance_cents: int = Field(default=0)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    user: Optional[User] = Relationship(back_populates="wallet")
    transactions: List["WalletTransaction"] = Relationship(back_populates="wallet")


class WalletTransaction(SQLModel, table=True):
    __tablename__ = "wallet_transactions"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    wallet_id: str = Field(foreign_key="wallets.id")
    amount_cents: int
    type: str
    reference_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    wallet: Optional[Wallet] = Relationship(back_populates="transactions")


# Import other models here so they register with the same SQLAlchemy mapper
# This avoids forward-ref resolution issues across modules
from backend.models.agent import Agent, KnowledgeBaseFile, AgentPriceSnapshot  # noqa: E402, F401
from backend.models.project import Project, ProjectAgent  # noqa: E402, F401
from backend.models.job import Job, JobStep  # noqa: E402, F401
