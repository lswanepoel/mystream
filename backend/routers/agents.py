import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from backend.database import get_session
from backend.dependencies import get_current_user
from backend.models.agent import Agent
from backend.models.user import User
from backend.schemas.agent import AgentCreate, AgentPublic, AgentUpdate

router = APIRouter(tags=["agents"])


def _to_public(agent: Agent, contributor_name: str | None = None) -> AgentPublic:
    return AgentPublic(
        id=agent.id,
        contributor_id=agent.contributor_id,
        contributor_name=contributor_name,
        name=agent.name,
        description=agent.description,
        agent_type=agent.agent_type,
        skill_tags=json.loads(agent.skill_tags),
        model=agent.model,
        floor_price_per_mtoken=agent.floor_price_per_mtoken,
        is_active=agent.is_active,
        has_knowledge_base=agent.has_knowledge_base,
        created_at=agent.created_at,
    )


@router.post("", response_model=AgentPublic)
def create_agent(req: AgentCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    agent = Agent(
        contributor_id=current_user.id,
        name=req.name,
        description=req.description,
        agent_type=req.agent_type,
        skill_tags=json.dumps(req.skill_tags),
        system_prompt=req.system_prompt,
        model=req.model,
        tool_definitions=json.dumps(req.tool_definitions) if req.tool_definitions else None,
        floor_price_per_mtoken=req.floor_price_per_mtoken,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return _to_public(agent, current_user.display_name)


@router.get("/mine", response_model=list[AgentPublic])
def my_agents(current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    agents = db.exec(select(Agent).where(Agent.contributor_id == current_user.id)).all()
    return [_to_public(a, current_user.display_name) for a in agents]


@router.get("/{agent_id}", response_model=AgentPublic)
def get_agent(agent_id: str, db: Session = Depends(get_session)):
    agent = db.get(Agent, agent_id)
    if not agent or not agent.is_active:
        raise HTTPException(status_code=404, detail="Agent not found")
    contributor = db.get(User, agent.contributor_id)
    return _to_public(agent, contributor.display_name if contributor else None)


@router.put("/{agent_id}", response_model=AgentPublic)
def update_agent(
    agent_id: str,
    req: AgentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if agent.contributor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your agent")

    if req.name is not None:
        agent.name = req.name
    if req.description is not None:
        agent.description = req.description
    if req.skill_tags is not None:
        agent.skill_tags = json.dumps(req.skill_tags)
    if req.system_prompt is not None:
        agent.system_prompt = req.system_prompt
    if req.floor_price_per_mtoken is not None:
        agent.floor_price_per_mtoken = req.floor_price_per_mtoken
    if req.is_active is not None:
        agent.is_active = req.is_active
    agent.updated_at = datetime.utcnow()

    db.add(agent)
    db.commit()
    db.refresh(agent)
    return _to_public(agent, current_user.display_name)


@router.delete("/{agent_id}")
def delete_agent(agent_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if agent.contributor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your agent")
    agent.is_active = False
    db.add(agent)
    db.commit()
    return {"ok": True}
