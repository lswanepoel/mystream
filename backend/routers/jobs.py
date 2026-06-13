import json
from datetime import datetime
from typing import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from sse_starlette.sse import EventSourceResponse

from backend.database import get_session
from backend.dependencies import get_current_user
from backend.models.agent import Agent
from backend.models.job import Job, JobStep
from backend.models.project import Project, ProjectAgent
from backend.models.user import User
from backend.schemas.job import JobCreate, JobPublic, JobStepPublic
from backend.services import bidding_engine, job_runner

router = APIRouter(tags=["jobs"])


def _step_to_public(step: JobStep, db: Session) -> JobStepPublic:
    agent = db.get(Agent, step.agent_id)
    return JobStepPublic(
        id=step.id,
        agent_id=step.agent_id,
        agent_name=agent.name if agent else None,
        agent_type=agent.agent_type if agent else None,
        position=step.position,
        bid_price_per_mtoken=step.bid_price_per_mtoken,
        input_text=step.input_text,
        output_text=step.output_text,
        status=step.status,
        tokens_total=step.tokens_total,
        total_cost_cents=step.total_cost_cents,
        creator_earning_cents=step.creator_earning_cents,
        platform_fee_cents=step.platform_fee_cents,
        error_message=step.error_message,
    )


def _job_to_public(job: Job, db: Session) -> JobPublic:
    steps = db.exec(select(JobStep).where(JobStep.job_id == job.id).order_by(JobStep.position)).all()
    total_cost = sum(s.total_cost_cents or 0 for s in steps) if steps else None
    return JobPublic(
        id=job.id,
        project_id=job.project_id,
        consumer_id=job.consumer_id,
        status=job.status,
        input_prompt=job.input_prompt,
        created_at=job.created_at,
        completed_at=job.completed_at,
        steps=[_step_to_public(s, db) for s in steps],
        total_cost_cents=total_cost if any(s.total_cost_cents is not None for s in steps) else None,
    )


def _build_steps_for_project(project_id: str, job_id: str, input_prompt: str, db: Session) -> list[JobStep]:
    pas = db.exec(
        select(ProjectAgent)
        .where(ProjectAgent.project_id == project_id)
        .order_by(ProjectAgent.position)
    ).all()

    steps = []
    for pa in pas:
        agent = db.get(Agent, pa.agent_id)
        if not agent or not agent.is_active:
            continue
        steps.append(JobStep(
            job_id=job_id,
            agent_id=pa.agent_id,
            position=pa.position,
            bid_price_per_mtoken=pa.max_bid_per_mtoken,
            floor_price_per_mtoken=agent.floor_price_per_mtoken,
            input_text=input_prompt,
        ))
    return steps


@router.post("", response_model=JobPublic)
def create_job(req: JobCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    if not req.project_id and not req.agent_id:
        raise HTTPException(status_code=422, detail="Provide project_id or agent_id")

    job = Job(consumer_id=current_user.id, input_prompt=req.input_prompt, project_id=req.project_id)
    db.add(job)
    db.flush()

    if req.project_id:
        project = db.get(Project, req.project_id)
        if not project or project.builder_id != current_user.id:
            raise HTTPException(status_code=404, detail="Project not found")
        steps = _build_steps_for_project(req.project_id, job.id, req.input_prompt, db)
        if not steps:
            raise HTTPException(status_code=422, detail="Project has no active agents")
        # Validate bids and balance for all steps
        for step in steps:
            agent = db.get(Agent, step.agent_id)
            bidding_engine.validate_and_check(db, agent, step.bid_price_per_mtoken, current_user.id)
        for step in steps:
            db.add(step)
    else:
        agent = db.get(Agent, req.agent_id)
        if not agent or not agent.is_active:
            raise HTTPException(status_code=404, detail="Agent not found")
        bid = req.max_bid_per_mtoken or agent.floor_price_per_mtoken
        bidding_engine.validate_and_check(db, agent, bid, current_user.id)
        db.add(JobStep(
            job_id=job.id,
            agent_id=agent.id,
            position=0,
            bid_price_per_mtoken=bid,
            floor_price_per_mtoken=agent.floor_price_per_mtoken,
            input_text=req.input_prompt,
        ))

    db.commit()
    db.refresh(job)
    return _job_to_public(job, db)


@router.get("/mine", response_model=list[JobPublic])
def my_jobs(
    status: str | None = None,
    limit: int = 20,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    q = select(Job).where(Job.consumer_id == current_user.id).order_by(Job.created_at.desc())
    if status:
        q = q.where(Job.status == status)
    jobs = db.exec(q.offset(offset).limit(limit)).all()
    return [_job_to_public(j, db) for j in jobs]


@router.get("/{job_id}", response_model=JobPublic)
def get_job(job_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.consumer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your job")
    return _job_to_public(job, db)


@router.get("/{job_id}/stream")
async def stream_job(
    job_id: str,
    api_key: str | None = None,
    db: Session = Depends(get_session),
):
    # Auth via query param for EventSource (can't set headers)
    from sqlmodel import select as sqlselect
    from backend.models.user import User as UserModel
    if api_key:
        current_user = db.exec(sqlselect(UserModel).where(UserModel.api_key == api_key)).first()
    else:
        raise HTTPException(status_code=401, detail="API key required")
    if not current_user:
        raise HTTPException(status_code=401, detail="Invalid API key")

    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.consumer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your job")

    steps = db.exec(select(JobStep).where(JobStep.job_id == job_id).order_by(JobStep.position)).all()
    if not steps:
        raise HTTPException(status_code=422, detail="No steps")

    job.status = "running"
    db.add(job)
    db.commit()

    consumer_id = current_user.id

    async def event_generator() -> AsyncIterator[dict]:
        prev_output = None

        for step in steps:
            agent = db.get(Agent, step.agent_id)
            if not agent:
                yield {"event": "error", "data": json.dumps({"step": step.position, "error": "Agent not found"})}
                continue

            step.status = "running"
            step.started_at = datetime.utcnow()
            if prev_output is not None:
                step.input_text = prev_output
            db.add(step)
            db.commit()

            yield {
                "event": "step_start",
                "data": json.dumps({
                    "step": step.position,
                    "agent_name": agent.name,
                    "agent_type": agent.agent_type,
                    "step_id": step.id,
                }),
            }

            try:
                if agent.agent_type == "tool":
                    output_text, usage = job_runner.run_tool_step(agent, step.input_text)
                    yield {"event": "token", "data": output_text}
                    job_runner.settle_step(db, step, agent, output_text, usage, consumer_id)
                else:
                    output_text = ""
                    usage = None
                    for chunk, u in job_runner.stream_skill_step(agent, step.input_text):
                        if chunk is not None:
                            output_text += chunk
                            yield {"event": "token", "data": chunk}
                        else:
                            usage = u
                    if usage:
                        job_runner.settle_step(db, step, agent, output_text, usage, consumer_id)
            except Exception as e:
                step.status = "failed"
                step.error_message = str(e)
                db.add(step)
                db.commit()
                yield {"event": "error", "data": json.dumps({"step": step.position, "error": str(e)})}
                break

            db.refresh(step)
            prev_output = step.output_text

            yield {
                "event": "step_done",
                "data": json.dumps({
                    "step": step.position,
                    "tokens_total": step.tokens_total,
                    "total_cost_cents": step.total_cost_cents,
                    "creator_earning_cents": step.creator_earning_cents,
                }),
            }

        db.refresh(job)
        all_steps = db.exec(select(JobStep).where(JobStep.job_id == job_id)).all()
        job.status = "completed" if all(s.status == "completed" for s in all_steps) else "failed"
        job.completed_at = datetime.utcnow()
        db.add(job)
        db.commit()

        total_cost = sum(s.total_cost_cents or 0 for s in all_steps)
        yield {
            "event": "done",
            "data": json.dumps({
                "job_id": job_id,
                "status": job.status,
                "total_cost_cents": total_cost,
            }),
        }

    return EventSourceResponse(event_generator())
