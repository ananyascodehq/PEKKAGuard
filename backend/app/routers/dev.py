"""Dev helpers so the frontend can trigger WS messages without the agent."""
from fastapi import APIRouter

from .. import mock_data
from ..ws import broadcaster

router = APIRouter(prefix="/api/dev", tags=["dev"])


@router.post("/emit/{kind}")
async def emit(kind: str) -> dict:
    """kind: allow | block | ask  (ask opens the ApprovalModal)."""
    evs = mock_data.mock_events()
    if kind == "ask":
        await broadcaster.broadcast("approval_required", evs[2])
    else:
        await broadcaster.broadcast("event", evs[1] if kind == "block" else evs[0])
    await broadcaster.broadcast("stats", mock_data.mock_stats())
    return {"emitted": kind}
