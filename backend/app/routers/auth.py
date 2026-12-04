import hmac

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import settings
from ..guard.context import Identity
from ..guard.identity import issue_token, load_policies, verify_token
from ..models import TokenRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/token", response_model=TokenResponse)
def token(req: TokenRequest) -> TokenResponse:
    if req.role not in load_policies():
        raise HTTPException(400, f"unknown role '{req.role}'")
    return TokenResponse(token=issue_token(req.agent_id, req.role))


def require_operator(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    """The human operator. Agent JWTs do not count: an agent must not approve its own calls."""
    expected = settings.operator_token.encode()
    if creds is None or not expected or not hmac.compare_digest(creds.credentials.encode(), expected):
        raise HTTPException(401, "operator token required", headers={"WWW-Authenticate": "Bearer"})


def current_identity(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Identity:
    if creds is None:
        raise HTTPException(401, "missing bearer token", headers={"WWW-Authenticate": "Bearer"})
    try:
        return verify_token(creds.credentials)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, f"invalid token: {exc}", headers={"WWW-Authenticate": "Bearer"})
