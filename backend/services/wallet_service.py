from datetime import datetime
from sqlmodel import Session, select

from backend.models.user import Wallet, WalletTransaction


def get_wallet(db: Session, user_id: str) -> Wallet | None:
    return db.exec(select(Wallet).where(Wallet.user_id == user_id)).first()


def get_balance(db: Session, user_id: str) -> int:
    wallet = get_wallet(db, user_id)
    return wallet.balance_cents if wallet else 0


def topup(db: Session, user_id: str, amount_cents: int) -> Wallet:
    wallet = get_wallet(db, user_id)
    wallet.balance_cents += amount_cents
    wallet.updated_at = datetime.utcnow()
    db.add(wallet)
    db.add(WalletTransaction(
        wallet_id=wallet.id,
        amount_cents=amount_cents,
        type="topup",
    ))
    db.commit()
    db.refresh(wallet)
    return wallet


def debit(db: Session, user_id: str, amount_cents: int, reference_id: str) -> None:
    wallet = get_wallet(db, user_id)
    wallet.balance_cents -= amount_cents
    wallet.updated_at = datetime.utcnow()
    db.add(wallet)
    db.add(WalletTransaction(
        wallet_id=wallet.id,
        amount_cents=-amount_cents,
        type="job_charge",
        reference_id=reference_id,
    ))


def credit(db: Session, user_id: str, amount_cents: int, txn_type: str, reference_id: str) -> None:
    wallet = get_wallet(db, user_id)
    if not wallet:
        return
    wallet.balance_cents += amount_cents
    wallet.updated_at = datetime.utcnow()
    db.add(wallet)
    db.add(WalletTransaction(
        wallet_id=wallet.id,
        amount_cents=amount_cents,
        type=txn_type,
        reference_id=reference_id,
    ))
