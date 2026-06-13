import json
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select, text

from backend.database import get_session
from backend.models.agent import Agent
from backend.models.user import User
from backend.schemas.agent import AgentPublic, MarketplaceListing

router = APIRouter(tags=["marketplace"])


@router.get("", response_model=list[MarketplaceListing])
def list_marketplace(
    tag: str | None = Query(default=None),
    agent_type: str | None = Query(default=None),
    sort: str = Query(default="price_desc"),
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0),
    db: Session = Depends(get_session),
):
    # Use raw SQL for the aggregation query
    sql = text("""
        SELECT
            a.id,
            a.contributor_id,
            a.name,
            a.description,
            a.agent_type,
            a.skill_tags,
            a.model,
            a.floor_price_per_mtoken,
            a.is_active,
            a.has_knowledge_base,
            a.created_at,
            u.display_name AS contributor_name,
            AVG(s.winning_bid_per_mtoken) AS avg_market_price,
            COUNT(DISTINCT j.id) AS job_count_24h
        FROM agents a
        LEFT JOIN users u ON u.id = a.contributor_id
        LEFT JOIN agent_price_snapshots s
            ON s.agent_id = a.id
            AND s.recorded_at > datetime('now', '-24 hours')
        LEFT JOIN job_steps j
            ON j.agent_id = a.id
            AND j.started_at > datetime('now', '-24 hours')
        WHERE a.is_active = 1
        GROUP BY a.id
    """)

    rows = db.exec(sql).all()

    results = []
    for row in rows:
        tags = json.loads(row.skill_tags) if row.skill_tags else []

        if tag and tag not in tags:
            continue
        if agent_type and row.agent_type != agent_type:
            continue

        agent_pub = AgentPublic(
            id=row.id,
            contributor_id=row.contributor_id,
            contributor_name=row.contributor_name,
            name=row.name,
            description=row.description,
            agent_type=row.agent_type,
            skill_tags=tags,
            model=row.model,
            floor_price_per_mtoken=row.floor_price_per_mtoken,
            is_active=bool(row.is_active),
            has_knowledge_base=bool(row.has_knowledge_base),
            created_at=row.created_at,
        )
        results.append(MarketplaceListing(
            agent=agent_pub,
            avg_market_price=row.avg_market_price,
            job_count_24h=row.job_count_24h or 0,
        ))

    # Sort
    if sort == "price_desc":
        results.sort(key=lambda x: x.avg_market_price or 0, reverse=True)
    elif sort == "price_asc":
        results.sort(key=lambda x: x.avg_market_price or float("inf"))
    elif sort == "newest":
        results.sort(key=lambda x: x.agent.created_at, reverse=True)
    elif sort == "volume":
        results.sort(key=lambda x: x.job_count_24h, reverse=True)

    return results[offset : offset + limit]


@router.get("/{agent_id}", response_model=MarketplaceListing)
def get_marketplace_agent(agent_id: str, db: Session = Depends(get_session)):
    sql = text("""
        SELECT
            a.id, a.contributor_id, a.name, a.description, a.agent_type,
            a.skill_tags, a.model, a.floor_price_per_mtoken, a.is_active,
            a.has_knowledge_base, a.created_at,
            u.display_name AS contributor_name,
            AVG(s.winning_bid_per_mtoken) AS avg_market_price,
            COUNT(DISTINCT j.id) AS job_count_24h
        FROM agents a
        LEFT JOIN users u ON u.id = a.contributor_id
        LEFT JOIN agent_price_snapshots s
            ON s.agent_id = a.id AND s.recorded_at > datetime('now', '-24 hours')
        LEFT JOIN job_steps j
            ON j.agent_id = a.id AND j.started_at > datetime('now', '-24 hours')
        WHERE a.id = :agent_id
        GROUP BY a.id
    """)
    row = db.exec(sql.bindparams(agent_id=agent_id)).first()
    if not row:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Agent not found")

    tags = json.loads(row.skill_tags) if row.skill_tags else []
    agent_pub = AgentPublic(
        id=row.id,
        contributor_id=row.contributor_id,
        contributor_name=row.contributor_name,
        name=row.name,
        description=row.description,
        agent_type=row.agent_type,
        skill_tags=tags,
        model=row.model,
        floor_price_per_mtoken=row.floor_price_per_mtoken,
        is_active=bool(row.is_active),
        has_knowledge_base=bool(row.has_knowledge_base),
        created_at=row.created_at,
    )
    return MarketplaceListing(
        agent=agent_pub,
        avg_market_price=row.avg_market_price,
        job_count_24h=row.job_count_24h or 0,
    )
