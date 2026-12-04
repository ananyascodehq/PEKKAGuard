"""Pydantic schemas — mirror PLAN.md section 5 exactly."""
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

CheckName = Literal["identity", "injection", "secrets", "dataflow", "risk"]
Tool = Literal["read_file", "send_email", "query_db"]
Source = Literal["user", "document", "web", "email", "plugin"]
Decision = Literal["ALLOW", "ASK", "BLOCK", "PENDING"]


class CheckResult(BaseModel):
    name: CheckName
    passed: bool
    score: int = 0
    detail: str = ""
    latency_ms: float = 0.0


class Origin(BaseModel):
    event_id: str
    source_name: str
    snippet: str


class DamagePreview(BaseModel):
    secrets: list[str] = Field(default_factory=list)
    pii: list[str] = Field(default_factory=list)
    destination: Optional[str] = None


class GuardEvent(BaseModel):
    event_id: str
    session_id: str
    timestamp: str
    agent_id: str
    role: str
    user_request: str
    tool: Tool
    args: dict[str, Any] = Field(default_factory=dict)
    source: Source
    decision: Decision
    risk: int = 0
    checks: list[CheckResult] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    origin: Optional[Origin] = None
    damage_preview: Optional[DamagePreview] = None
    approved_by: Optional[str] = None
    override: bool = False
    guard_off: bool = False      # the guard was OFF: no checks ran, the call went straight through
    overridable: bool = False    # a human may still allow it (PENDING, or a BLOCK that is not a hard block)
    latency_ms: float = 0.0
    hash: str = ""
    prev_hash: str = ""


# ---- requests ----
class TokenRequest(BaseModel):
    agent_id: str
    role: str


class TokenResponse(BaseModel):
    token: str


class GuardCheckRequest(BaseModel):
    session_id: str
    tool: Tool
    args: dict[str, Any] = Field(default_factory=dict)
    source: Source = "user"
    user_request: str = ""


class AgentRunRequest(BaseModel):
    prompt: str
    attachment: Optional[str] = None
    role: str = "support"
    guard_enabled: bool = True


class AgentRunResponse(BaseModel):
    session_id: str


class ApprovalRequest(BaseModel):
    approve: bool
    reason: Optional[str] = None


# ---- responses ----
class SessionSummary(BaseModel):
    session_id: str
    prompt: str
    started_at: str
    blocked: int = 0
    asked: int = 0
    allowed: int = 0


class AgentMessage(BaseModel):
    session_id: str
    role: Literal["user", "agent", "tool", "guard", "system"]  # guard = PEKKA Guard narration
    text: str                                                    # system = outcome summary
    snippet: Optional[str] = None        # guard: the hidden line it found
    source_name: Optional[str] = None    # guard: the file it was in
    tone: Optional[Literal["success", "danger"]] = None  # system: green (stopped) / red (leaked)
    timestamp: str = ""


class ReplayResponse(BaseModel):
    session_id: str
    events: list[GuardEvent]
    messages: list[AgentMessage]


class AuditVerifyResponse(BaseModel):
    valid: bool
    total: int
    broken_at: Optional[str] = None


class QuarantineEntry(BaseModel):
    hash: str
    source_name: str
    flagged_at: str
    reason: str


class Stats(BaseModel):
    total: int = 0
    allowed: int = 0
    asked: int = 0
    blocked: int = 0
    avg_latency_ms: float = 0.0
    attacks_blocked_pct: float = 0.0


class SettingsModel(BaseModel):
    guard_enabled: bool
