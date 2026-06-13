import json
from fastapi import APIRouter, Depends
from sqlmodel import Session, select, func, text

from backend.database import get_session
from backend.dependencies import get_current_user
from backend.models.agent import Agent
from backend.models.job import JobStep
from backend.models.user import User

router = APIRouter(tags=["dashboard"])


@router.get("/earnings")
def earnings(current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    agents = db.exec(select(Agent).where(Agent.contributor_id == current_user.id)).all()
    agent_ids = [a.id for a in agents]

    if not agent_ids:
        return {"total_earned_cents": 0, "jobs_run": 0, "agents": []}

    placeholders = ",".join(f"'{aid}'" for aid in agent_ids)
    sql = text(f"""
        SELECT
            agent_id,
            COUNT(*) AS jobs_run,
            SUM(creator_earning_cents) AS total_earned,
            AVG(bid_price_per_mtoken) AS avg_bid,
            SUM(tokens_total) AS total_tokens
        FROM job_steps
        WHERE agent_id IN ({placeholders}) AND status = 'completed'
        GROUP BY agent_id
    """)
    rows = {row.agent_id: row for row in db.exec(sql).all()}

    agent_stats = []
    total_earned = 0
    total_jobs = 0

    for agent in agents:
        row = rows.get(agent.id)
        earned = int(row.total_earned or 0) if row else 0
        jobs = int(row.jobs_run or 0) if row else 0
        total_earned += earned
        total_jobs += jobs
        agent_stats.append({
            "id": agent.id,
            "name": agent.name,
            "agent_type": agent.agent_type,
            "skill_tags": json.loads(agent.skill_tags),
            "floor_price_per_mtoken": agent.floor_price_per_mtoken,
            "is_active": agent.is_active,
            "jobs_run": jobs,
            "total_earned_cents": earned,
            "avg_bid_per_mtoken": float(row.avg_bid) if row and row.avg_bid else None,
            "total_tokens": int(row.total_tokens or 0) if row else 0,
        })

    return {
        "total_earned_cents": total_earned,
        "total_earned_display": f"${total_earned / 100:.2f}",
        "jobs_run": total_jobs,
        "agents": agent_stats,
    }


@router.get("/agent/{agent_id}/analytics")
def agent_analytics(
    agent_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    agent = db.get(Agent, agent_id)
    if not agent or agent.contributor_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Agent not found")

    # Price history (last 7 days, hourly buckets)
    history_sql = text("""
        SELECT
            strftime('%Y-%m-%dT%H:00:00', recorded_at) AS hour,
            AVG(winning_bid_per_mtoken) AS avg_bid,
            COUNT(*) AS count
        FROM agent_price_snapshots
        WHERE agent_id = :agent_id
            AND recorded_at > datetime('now', '-7 days')
        GROUP BY hour
        ORDER BY hour
    """)
    history = [
        {"hour": r.hour, "avg_bid": r.avg_bid, "count": r.count}
        for r in db.exec(history_sql.bindparams(agent_id=agent_id)).all()
    ]

    return {
        "agent_id": agent_id,
        "name": agent.name,
        "price_history": history,
    }
