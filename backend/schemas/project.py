from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

from backend.schemas.agent import AgentPublic


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectAgentAdd(BaseModel):
    agent_id: str
    position: int
    max_bid_per_mtoken: int = 5000


class ProjectAgentPublic(BaseModel):
    id: str
    agent_id: str
    position: int
    max_bid_per_mtoken: int
    agent: Optional[AgentPublic] = None


class ProjectPublic(BaseModel):
    id: str
    builder_id: str
    name: str
    description: Optional[str]
    created_at: datetime
    agents: List[ProjectAgentPublic] = []
