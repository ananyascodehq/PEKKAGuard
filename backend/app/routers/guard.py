import uuid

from fastapi import APIRouter

from .. import mock_data
from ..models import GuardCheckRequest, GuardEvent
from ..ws import broadcaster

router = APIRouter(prefix="/api/guard", tags=["guard"])


@router.post("/check", response_model=GuardEvent)
async def check(req: GuardCheckRequest) -> GuardEvent:
    """STUB: blocks secrets.env reads, allows everything else."""
    template = mock_data.mock_events()[1 if "secret" in str(req.args) else 0]
    event = template.model_copy(update={
        "event_id": f"evt_{uuid.uuid4().hex[:6]}",
        "session_id": req.session_id, "tool": req.tool,
        "args": req.args, "source": req.source,
        "user_request": req.user_request, "timestamp": mock_data.NOW(),
    })
    await broadcaster.broadcast("event", event)
    return event
