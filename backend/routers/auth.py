from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from backend.database import get_session
from backend.dependencies import get_current_user
from backend.models.user import User, Wallet
from backend.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, UserProfile
from backend.services.auth_service import generate_api_key, hash_password, verify_password
from backend.services.wallet_service import get_balance

router = APIRouter(tags=["auth"])


@router.post("/register", response_model=LoginResponse)
def register(req: RegisterRequest, db: Session = Depends(get_session)):
    if db.exec(select(User).where(User.email == req.email)).first():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=req.email,
        password_hash=hash_password(req.password),
        api_key=generate_api_key(),
        role=req.role,
        display_name=req.display_name,
    )
    db.add(user)
    db.flush()
    db.add(Wallet(user_id=user.id))
    db.commit()
    db.refresh(user)

    return LoginResponse(
        api_key=user.api_key,
        user_id=user.id,
        display_name=user.display_name,
        role=user.role,
        balance_cents=0,
    )


@router.post("/login", response_model=LoginResponse)
def login(req: LoginRequest, db: Session = Depends(get_session)):
    user = db.exec(select(User).where(User.email == req.email)).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return LoginResponse(
        api_key=user.api_key,
        user_id=user.id,
        display_name=user.display_name,
        role=user.role,
        balance_cents=get_balance(db, user.id),
    )


@router.get("/me", response_model=UserProfile)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    return UserProfile(
        id=current_user.id,
        email=current_user.email,
        display_name=current_user.display_name,
        role=current_user.role,
        balance_cents=get_balance(db, current_user.id),
        created_at=current_user.created_at,
    )
