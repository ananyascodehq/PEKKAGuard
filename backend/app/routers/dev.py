"""Dev helpers so the frontend can trigger WS messages without the agent.
Off unless DEV_ROUTES_ENABLED=true, and then only for the operator."""
from fastapi import APIRouter, Depends, HTTPException

from .. import audit, mock_data
from ..config import settings
from ..guard import quarantine
from ..ws import broadcaster
from .auth import require_operator


def require_dev_routes() -> None:
    if not settings.dev_routes_enabled:
        raise HTTPException(404, "dev routes are disabled (set DEV_ROUTES_ENABLED=true)")


router = APIRouter(prefix="/api/dev", tags=["dev"],
                   dependencies=[Depends(require_dev_routes), Depends(require_operator)])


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


@router.post("/tamper/{event_id}")
def tamper(event_id: str) -> dict:
    """Demo step 6: edit an audit row in SQLite without re-hashing; /api/audit/verify catches it."""
    if not audit.tamper(event_id):
        raise HTTPException(404, "no audit row for that event_id")
    return {"tampered": event_id}


@router.delete("/quarantine")
def clear_quarantine() -> dict:
    """Between demo rehearsals: forget quarantined documents and domains."""
    return {"cleared": quarantine.clear()}
