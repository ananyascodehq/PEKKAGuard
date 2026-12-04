from fastapi import APIRouter, Depends, HTTPException

from ..agent import graph
from ..guard.identity import load_policies
from ..models import AgentRunRequest, AgentRunResponse
from .auth import require_operator

router = APIRouter(prefix="/api/agent", tags=["agent"], dependencies=[Depends(require_operator)])


@router.post("/run", response_model=AgentRunResponse)
async def run(req: AgentRunRequest) -> AgentRunResponse:
    """Start the demo agent. Returns at once; its messages and tool calls arrive over /ws/events."""
    if req.role not in load_policies():
        raise HTTPException(400, f"unknown role '{req.role}'")
    return AgentRunResponse(session_id=graph.start(req))
