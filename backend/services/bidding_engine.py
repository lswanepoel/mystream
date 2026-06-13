from fastapi import HTTPException
from sqlmodel import Session

from backend.models.agent import Agent
from backend.services.wallet_service import get_balance

MAX_EXPECTED_TOKENS = 4096


def validate_and_check(
    db: Session,
    agent: Agent,
    bid_per_mtoken: int,
    consumer_id: str,
) -> None:
    if bid_per_mtoken < agent.floor_price_per_mtoken:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "bid_below_floor",
                "floor_price_per_mtoken": agent.floor_price_per_mtoken,
                "your_bid": bid_per_mtoken,
            },
        )

    estimated_max_cost_cents = int(bid_per_mtoken * MAX_EXPECTED_TOKENS / 10_000)
    balance = get_balance(db, consumer_id)

    if balance < estimated_max_cost_cents:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "insufficient_balance",
                "balance_cents": balance,
                "estimated_max_cost_cents": estimated_max_cost_cents,
            },
        )
