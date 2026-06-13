from typing import Optional, List
from datetime import datetime
import uuid

from sqlmodel import SQLModel, Field, Relationship


class Project(SQLModel, table=True):
    __tablename__ = "projects"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    builder_id: str = Field(foreign_key="users.id")
    name: str
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    builder: Optional["User"] = Relationship(back_populates="projects")
    project_agents: List["ProjectAgent"] = Relationship(back_populates="project")
    jobs: List["Job"] = Relationship(back_populates="project")


class ProjectAgent(SQLModel, table=True):
    __tablename__ = "project_agents"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    project_id: str = Field(foreign_key="projects.id")
    agent_id: str = Field(foreign_key="agents.id")
    position: int = Field(default=0)
    max_bid_per_mtoken: int = Field(default=5000)
    config: Optional[str] = None

    project: Optional[Project] = Relationship(back_populates="project_agents")
    agent: Optional["Agent"] = Relationship(back_populates="project_agents")
