import json
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from backend.database import get_session
from backend.dependencies import get_current_user
from backend.models.agent import Agent
from backend.models.project import Project, ProjectAgent
from backend.models.user import User
from backend.schemas.agent import AgentPublic
from backend.schemas.project import ProjectAgentAdd, ProjectAgentPublic, ProjectCreate, ProjectPublic

router = APIRouter(tags=["projects"])


def _agent_to_public(agent: Agent, contributor_name: str | None = None) -> AgentPublic:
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


def _project_to_public(project: Project, db: Session) -> ProjectPublic:
    pas = db.exec(
        select(ProjectAgent)
        .where(ProjectAgent.project_id == project.id)
        .order_by(ProjectAgent.position)
    ).all()

    agents_public = []
    for pa in pas:
        agent = db.get(Agent, pa.agent_id)
        contributor = db.get(User, agent.contributor_id) if agent else None
        agents_public.append(ProjectAgentPublic(
            id=pa.id,
            agent_id=pa.agent_id,
            position=pa.position,
            max_bid_per_mtoken=pa.max_bid_per_mtoken,
            agent=_agent_to_public(agent, contributor.display_name if contributor else None) if agent else None,
        ))

    return ProjectPublic(
        id=project.id,
        builder_id=project.builder_id,
        name=project.name,
        description=project.description,
        created_at=project.created_at,
        agents=agents_public,
    )


@router.post("", response_model=ProjectPublic)
def create_project(req: ProjectCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    project = Project(
        builder_id=current_user.id,
        name=req.name,
        description=req.description,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _project_to_public(project, db)


@router.get("/mine", response_model=list[ProjectPublic])
def my_projects(current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    projects = db.exec(select(Project).where(Project.builder_id == current_user.id)).all()
    return [_project_to_public(p, db) for p in projects]


@router.get("/{project_id}", response_model=ProjectPublic)
def get_project(project_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.builder_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your project")
    return _project_to_public(project, db)


@router.post("/{project_id}/agents", response_model=ProjectAgentPublic)
def add_agent_to_project(
    project_id: str,
    req: ProjectAgentAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    project = db.get(Project, project_id)
    if not project or project.builder_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    agent = db.get(Agent, req.agent_id)
    if not agent or not agent.is_active:
        raise HTTPException(status_code=404, detail="Agent not found")

    if req.max_bid_per_mtoken < agent.floor_price_per_mtoken:
        raise HTTPException(
            status_code=409,
            detail={"error": "bid_below_floor", "floor": agent.floor_price_per_mtoken},
        )

    pa = ProjectAgent(
        project_id=project_id,
        agent_id=req.agent_id,
        position=req.position,
        max_bid_per_mtoken=req.max_bid_per_mtoken,
    )
    db.add(pa)
    db.commit()
    db.refresh(pa)

    contributor = db.get(User, agent.contributor_id)
    return ProjectAgentPublic(
        id=pa.id,
        agent_id=pa.agent_id,
        position=pa.position,
        max_bid_per_mtoken=pa.max_bid_per_mtoken,
        agent=_agent_to_public(agent, contributor.display_name if contributor else None),
    )


@router.delete("/{project_id}/agents/{pa_id}")
def remove_agent_from_project(
    project_id: str,
    pa_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    project = db.get(Project, project_id)
    if not project or project.builder_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")
    pa = db.get(ProjectAgent, pa_id)
    if not pa or pa.project_id != project_id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(pa)
    db.commit()
    return {"ok": True}
