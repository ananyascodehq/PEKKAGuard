from fastapi import APIRouter, HTTPException

from ..models import ApprovalRequest, GuardEvent
from ..service import ApprovalError, resolve_approval

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


@router.post("/{event_id}", response_model=GuardEvent)
async def resolve(event_id: str, body: ApprovalRequest) -> GuardEvent:
    try:
        return await resolve_approval(event_id, body)
    except ApprovalError as exc:
        raise HTTPException(exc.status, exc.detail)
