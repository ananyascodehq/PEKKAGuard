from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter

from ..config import settings
from ..models import TokenRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse)
def issue_token(req: TokenRequest) -> TokenResponse:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    token = jwt.encode(
        {"agent_id": req.agent_id, "role": req.role, "exp": exp},
        settings.jwt_secret, algorithm="HS256",
    )
    return TokenResponse(token=token)
