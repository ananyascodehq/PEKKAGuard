import uuid

from fastapi import APIRouter

from .. import mock_data
from ..models import AgentRunRequest, AgentRunResponse
from ..ws import broadcaster

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post("/run", response_model=AgentRunResponse)
async def run(req: AgentRunRequest) -> AgentRunResponse:
    """STUB: no real agent yet — emits canned messages over WS."""
    session_id = f"ses_{uuid.uuid4().hex[:6]}"
    await broadcaster.broadcast(
        "agent_message", {"session_id": session_id, "role": "user", "text": req.prompt}
    )
    for ev in mock_data.mock_events()[:2]:
        await broadcaster.broadcast("event", ev.model_copy(update={"session_id": session_id}))
    return AgentRunResponse(session_id=session_id)
