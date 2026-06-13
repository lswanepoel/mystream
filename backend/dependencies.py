from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlmodel import Session, select

from backend.database import get_session
from backend.models.user import User

api_key_header = APIKeyHeader(name="Authorization", auto_error=False)


def get_current_user(
    authorization: str = Security(api_key_header),
    db: Session = Depends(get_session),
) -> User:
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing API key")

    key = authorization.removeprefix("Bearer ").strip()
    user = db.exec(select(User).where(User.api_key == key)).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid API key")

    return user
