"""What every check sees, and what it hands to the risk engine."""
from dataclasses import dataclass, field

from ..models import GuardCheckRequest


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
    secrets: list[str] = field(default_factory=list)       # masked, safe to show
    pii: list[str] = field(default_factory=list)           # masked, safe to show
    destinations: list[str] = field(default_factory=list)  # external recipients
    hard_block: str | None = None                          # can never be approved

    def signal(self, name: str, points: int, reason: str) -> None:
        self.signals[name] = points
        if reason not in self.reasons:
            self.reasons.append(reason)
