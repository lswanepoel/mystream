from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: Optional[str] = None
    role: str = "both"


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    api_key: str
    user_id: str
    display_name: Optional[str]
    role: str
    balance_cents: int


class UserProfile(BaseModel):
    id: str
    email: str
    display_name: Optional[str]
    role: str
    balance_cents: int
    created_at: datetime
