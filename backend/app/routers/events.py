from typing import Optional

from fastapi import APIRouter

from .. import mock_data
from ..models import AuditVerifyResponse, GuardEvent, ReplayResponse, SessionSummary

router = APIRouter(prefix="/api", tags=["events"])


@router.get("/events", response_model=list[GuardEvent])
def list_events(session_id: Optional[str] = None) -> list[GuardEvent]:
    evs = mock_data.mock_events()
    return [e for e in evs if e.session_id == session_id] if session_id else evs


@router.get("/sessions", response_model=list[SessionSummary])
def list_sessions() -> list[SessionSummary]:
    return mock_data.mock_sessions()


@router.get("/sessions/{session_id}/replay", response_model=ReplayResponse)
def replay(session_id: str) -> ReplayResponse:
    evs = [e for e in mock_data.mock_events() if e.session_id == session_id]
    return ReplayResponse(session_id=session_id, events=evs,
                          messages=mock_data.mock_messages(session_id))


@router.get("/audit", response_model=list[GuardEvent])
def audit() -> list[GuardEvent]:
    return mock_data.mock_events()


@router.get("/audit/verify", response_model=AuditVerifyResponse)
def verify() -> AuditVerifyResponse:
    return AuditVerifyResponse(valid=True, total=len(mock_data.mock_events()), broken_at=None)
