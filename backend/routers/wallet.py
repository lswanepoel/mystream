from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from backend.database import get_session
from backend.dependencies import get_current_user
from backend.models.user import User, WalletTransaction
from backend.models.user import Wallet
from backend.schemas.wallet import BalanceResponse, TopupRequest, TransactionPublic
from backend.services.wallet_service import get_balance, get_wallet, topup

router = APIRouter(tags=["wallet"])


@router.post("/topup", response_model=BalanceResponse)
def wallet_topup(req: TopupRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    amount_cents = int(req.amount_dollars * 100)
    wallet = topup(db, current_user.id, amount_cents)
    return BalanceResponse(
        balance_cents=wallet.balance_cents,
        balance_display=f"${wallet.balance_cents / 100:.2f}",
    )


@router.get("/balance", response_model=BalanceResponse)
def wallet_balance(current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    balance = get_balance(db, current_user.id)
    return BalanceResponse(
        balance_cents=balance,
        balance_display=f"${balance / 100:.2f}",
    )


@router.get("/transactions", response_model=list[TransactionPublic])
def wallet_transactions(
    limit: int = 20,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    wallet = get_wallet(db, current_user.id)
    if not wallet:
        return []
    txns = db.exec(
        select(WalletTransaction)
        .where(WalletTransaction.wallet_id == wallet.id)
        .order_by(WalletTransaction.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return [
        TransactionPublic(
            id=t.id,
            amount_cents=t.amount_cents,
            type=t.type,
            reference_id=t.reference_id,
            created_at=t.created_at,
        )
        for t in txns
    ]
