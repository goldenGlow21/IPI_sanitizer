"""What the sanitizer will do about a finding, and why.

Every action is an edit that either happens or does not. There is no category for
"leave it but worry about it": that would let a decision be deferred forever, and
the report already carries the confidence level that doubt belongs in.
"""

from dataclasses import dataclass
from enum import Enum

from ipi_sanitizer.findings import Finding


class Action(Enum):
    REMOVE = "remove"  # the whole thing goes
    REWRITE = "rewrite"  # only the offending characters go, the rest stays
    KEEP = "keep"


@dataclass(frozen=True)
class Decision:
    finding: Finding
    action: Action
    reason: str

    def __post_init__(self) -> None:
        if not self.reason:
            raise ValueError("a decision the report cannot explain is not a decision")
