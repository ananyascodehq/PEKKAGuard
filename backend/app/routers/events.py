from typing import Optional

from fastapi import APIRouter

from .. import store
from ..models import AuditVerifyResponse, GuardEvent, ReplayResponse, SessionSummary

router = APIRouter(prefix="/api", tags=["events"])


@router.get("/events", response_model=list[GuardEvent])
def list_events(session_id: Optional[str] = None) -> list[GuardEvent]:
    return store.list_events(session_id)


@router.get("/sessions", response_model=list[SessionSummary])
def list_sessions() -> list[SessionSummary]:
    return store.list_sessions()


@router.get("/sessions/{session_id}/replay", response_model=ReplayResponse)
def replay(session_id: str) -> ReplayResponse:
    return ReplayResponse(session_id=session_id, events=store.list_events(session_id),
                          messages=store.list_messages(session_id))


@router.get("/audit", response_model=list[GuardEvent])
def audit() -> list[GuardEvent]:
    return store.list_events()


@router.get("/audit/verify", response_model=AuditVerifyResponse)
def verify() -> AuditVerifyResponse:
    # STUB until the hash chain lands in Phase 2
    return AuditVerifyResponse(valid=True, total=len(store.list_events()), broken_at=None)
