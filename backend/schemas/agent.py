from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class AgentCreate(BaseModel):
    name: str
    description: Optional[str] = None
    agent_type: str  # knowledge | skill | tool
    skill_tags: List[str] = []
    system_prompt: str
    model: str = "claude-haiku-4-5-20251001"
    tool_definitions: Optional[List[dict]] = None
    floor_price_per_mtoken: int = 3000


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    skill_tags: Optional[List[str]] = None
    system_prompt: Optional[str] = None
    floor_price_per_mtoken: Optional[int] = None
    is_active: Optional[bool] = None


class AgentPublic(BaseModel):
    id: str
    contributor_id: str
    contributor_name: Optional[str] = None
    name: str
    description: Optional[str]
    agent_type: str
    skill_tags: List[str]
    model: str
    floor_price_per_mtoken: int
    is_active: bool
    has_knowledge_base: bool
    created_at: datetime


class MarketplaceListing(BaseModel):
    agent: AgentPublic
    avg_market_price: Optional[float]
    job_count_24h: int


class KnowledgeBaseFilePublic(BaseModel):
    id: str
    filename: str
    file_size_bytes: int
    chunk_count: int
    status: str
    uploaded_at: datetime
