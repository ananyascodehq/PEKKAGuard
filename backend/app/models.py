"""Pydantic schemas — mirror PLAN.md section 5 exactly."""
import json
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

MAX_ARGS_CHARS = 50_000     # all tool arguments of one call, as JSON
MAX_ARGS_DEPTH = 5
MAX_LIST_ITEMS = 50
MAX_ATTACHMENTS = 10
MAX_PROMPT_CHARS = 4_000
Id = Annotated[str, Field(max_length=100)]
Prompt = Annotated[str, Field(max_length=MAX_PROMPT_CHARS)]


def _check_shape(value: Any, depth: int = 1) -> None:
    if not isinstance(value, (dict, list)):
        return
    if depth > MAX_ARGS_DEPTH:
        raise ValueError(f"nested more than {MAX_ARGS_DEPTH} levels")
    if len(value) > MAX_LIST_ITEMS:
        raise ValueError(f"more than {MAX_LIST_ITEMS} items in one object or list")
    for item in value.values() if isinstance(value, dict) else value:
        _check_shape(item, depth + 1)

CheckName = Literal["identity", "injection", "secrets", "dataflow", "risk"]
Tool = Literal["read_file", "send_email", "query_db", "post_slack"]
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
    agent_id: Id
    role: Id


class TokenResponse(BaseModel):
    token: str


class GuardCheckRequest(BaseModel):
    session_id: Id
    tool: Tool
    args: dict[str, Any] = Field(default_factory=dict)
    source: Source = "user"
    user_request: Prompt = ""

    @field_validator("args")
    @classmethod
    def _bounded(cls, args: dict[str, Any]) -> dict[str, Any]:
        _check_shape(args)
        attached = args.get("attachments")
        if isinstance(attached, list) and len(attached) > MAX_ATTACHMENTS:
            raise ValueError(f"more than {MAX_ATTACHMENTS} attachments")
        text = json.dumps(args, ensure_ascii=False)
        text.encode("utf-8")  # a lone surrogate cannot be hashed or stored: reject it here (422)
        if len(text) > MAX_ARGS_CHARS:
            raise ValueError(f"arguments larger than {MAX_ARGS_CHARS} characters")
        return args


class AgentRunRequest(BaseModel):
    prompt: Prompt
    attachment: Optional[str] = Field(default=None, max_length=255)
    role: Id = "support"
    guard_enabled: bool = True


class AgentRunResponse(BaseModel):
    session_id: str


class ApprovalRequest(BaseModel):
    approve: bool
    reason: Optional[str] = Field(default=None, max_length=1000)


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
    reason: Optional[str] = None  # set when the rows chain but the log as a whole does not add up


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
