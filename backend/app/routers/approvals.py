from fastapi import APIRouter, Depends, HTTPException

from ..approval import ApprovalError, resolve as resolve_approval
from ..models import ApprovalRequest, GuardEvent
from .auth import require_operator

router = APIRouter(prefix="/api/approvals", tags=["approvals"], dependencies=[Depends(require_operator)])


@router.post("/{event_id}", response_model=GuardEvent)
async def resolve(event_id: str, body: ApprovalRequest) -> GuardEvent:
    """PENDING -> Allow/Deny. BLOCK -> approve = one-click override (403 for hard blocks)."""
    try:
        return await resolve_approval(event_id, body)
    except ApprovalError as exc:
        raise HTTPException(exc.status, exc.detail)
