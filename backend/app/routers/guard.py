from fastapi import APIRouter, Depends

from ..guard.context import Identity
from ..models import GuardCheckRequest, GuardEvent
from ..service import guard_and_execute
from .auth import current_identity

router = APIRouter(prefix="/api/guard", tags=["guard"])


@router.post("/check", response_model=GuardEvent)
async def check(req: GuardCheckRequest, who: Identity = Depends(current_identity)) -> GuardEvent:
    """Runs the checks; ALLOW executes the real tool, ASK waits for /api/approvals."""
    event, _ = await guard_and_execute(req, who)
    return event
