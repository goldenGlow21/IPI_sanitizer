"""What one run of the tool produced.

Scanning and sanitising differ in one thing only: whether a file was written.
Both find the same content and reach the same decisions, so both produce this,
and the report has one shape to render.
"""

from dataclasses import dataclass
from pathlib import Path

from ipi_sanitizer.findings import Confidence, Finding
from ipi_sanitizer.policy import Action, Decision


@dataclass(frozen=True)
class Outcome:
    source: Path
    decisions: tuple[Decision, ...] = ()
    sanitised: Path | None = None  # None when nothing was written
    removed: int = 0

    @property
    def findings(self) -> tuple[Finding, ...]:
        """Derived, so a finding can never drift from the decision about it."""
        return tuple(decision.finding for decision in self.decisions)

    @property
    def confirmed(self) -> int:
        return sum(1 for f in self.findings if f.confidence is Confidence.CONFIRMED)

    @property
    def marked_for_removal(self) -> int:
        return sum(1 for d in self.decisions if d.action is Action.REMOVE)
