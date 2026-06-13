from typing import Optional, List
from datetime import datetime
import uuid

from sqlmodel import SQLModel, Field, Relationship


class Agent(SQLModel, table=True):
    __tablename__ = "agents"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    contributor_id: str = Field(foreign_key="users.id")
    name: str
    description: Optional[str] = None
    agent_type: str
    skill_tags: str = Field(default="[]")
    system_prompt: str
    model: str = Field(default="claude-haiku-4-5-20251001")
    tool_definitions: Optional[str] = None
    floor_price_per_mtoken: int = Field(default=3000)
    is_active: bool = Field(default=True)
    has_knowledge_base: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    contributor: Optional["User"] = Relationship(back_populates="agents")
    knowledge_base_files: List["KnowledgeBaseFile"] = Relationship(back_populates="agent")
    price_snapshots: List["AgentPriceSnapshot"] = Relationship(back_populates="agent")
    project_agents: List["ProjectAgent"] = Relationship(back_populates="agent")
    job_steps: List["JobStep"] = Relationship(back_populates="agent")


class KnowledgeBaseFile(SQLModel, table=True):
    __tablename__ = "knowledge_base_files"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    agent_id: str = Field(foreign_key="agents.id")
    filename: str
    file_size_bytes: int = Field(default=0)
    chunk_count: int = Field(default=0)
    status: str = Field(default="processing")

    uploaded_at: datetime = Field(default_factory=datetime.utcnow)

    agent: Optional[Agent] = Relationship(back_populates="knowledge_base_files")


class AgentPriceSnapshot(SQLModel, table=True):
    __tablename__ = "agent_price_snapshots"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    agent_id: str = Field(foreign_key="agents.id")
    winning_bid_per_mtoken: int
    recorded_at: datetime = Field(default_factory=datetime.utcnow)

    agent: Optional[Agent] = Relationship(back_populates="price_snapshots")
