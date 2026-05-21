"""Auth v1 API: issues JWT tokens for development / adjudicator access."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException
from jose import jwt
from pydantic import BaseModel

from app.config import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])

_DEV_USERS: dict[str, dict] = {
    "adjudicator@claims.test": {
        "password": "claims123",
        "sub": "adjudicator-001",
        "insurer_id": "INS001",
        "role": "adjudicator",
    },
}


class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/token", response_model=TokenResponse)
async def get_token(body: TokenRequest) -> TokenResponse:
    """Issue a 24-hour JWT for a known dev user."""
    user = _DEV_USERS.get(body.username)
    if not user or user["password"] != body.password:
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    settings = get_settings()
    payload = {
        "sub": user["sub"],
        "insurer_id": user["insurer_id"],
        "role": user["role"],
        "exp": datetime.now(tz=timezone.utc) + timedelta(hours=24),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return TokenResponse(access_token=token)
