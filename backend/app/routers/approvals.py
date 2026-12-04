from fastapi import APIRouter, HTTPException

from .. import mock_data
from ..models import ApprovalRequest, GuardEvent
from ..ws import broadcaster

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


@router.post("/{event_id}", response_model=GuardEvent)
async def resolve(event_id: str, body: ApprovalRequest) -> GuardEvent:
    """STUB: resolves any known mock event; unknown ids use the pending one."""
    events = {e.event_id: e for e in mock_data.mock_events()}
    base = events.get(event_id) or events["evt_02"]
    event = base.model_copy(update={
        "event_id": event_id,
        "decision": "ALLOW" if body.approve else "BLOCK",
        "approved_by": "human", "override": body.approve,
    })
    await broadcaster.broadcast("approval_resolved", event)
    return event
