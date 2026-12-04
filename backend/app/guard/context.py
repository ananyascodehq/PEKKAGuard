"""What every check sees, and what it hands to the risk engine."""
from dataclasses import dataclass, field

from ..models import GuardCheckRequest, Origin

# Which check owns (and displays) each risk signal.
SIGNAL_OWNER = {
    "rbac": "identity", "external": "identity",
    "injection": "injection", "injection_args": "injection", "llm": "injection",
    "sensitive_data": "secrets", "secret_exfil": "secrets",
    "taint": "dataflow", "quarantine": "dataflow",
}


@dataclass
class Identity:
    agent_id: str
    role: str


@dataclass
class Context:
    request: GuardCheckRequest
    identity: Identity
    signals: dict[str, int] = field(default_factory=dict)  # signal name -> points
    reasons: list[str] = field(default_factory=list)
    notes: dict[str, list[str]] = field(default_factory=dict)  # check -> extra detail
    secrets: list[str] = field(default_factory=list)       # masked, safe to show
    pii: list[str] = field(default_factory=list)           # masked, safe to show
    destinations: list[str] = field(default_factory=list)  # external recipients
    origin: Origin | None = None
    hard_block: str | None = None                          # can never be approved

    def signal(self, name: str, points: int, reason: str) -> None:
        self.signals[name] = points
        self.reason(reason)

    def reason(self, reason: str) -> None:
        if reason not in self.reasons:
            self.reasons.append(reason)

    def note(self, check: str, text: str) -> None:
        self.notes.setdefault(check, []).append(text)

    def owned_points(self, check: str) -> int:
        return sum(p for name, p in self.signals.items()
                   if SIGNAL_OWNER.get(name, name.removesuffix("_error")) == check)
