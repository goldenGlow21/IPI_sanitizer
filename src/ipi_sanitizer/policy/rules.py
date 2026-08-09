"""Turns findings into actions.

Removal is the default, because the original file is kept and an over-eager
removal is therefore recoverable while a missed injection is not.

Exemptions are enumerated here and nowhere else. Each names the legitimate use it
protects and the risk it accepts, so neither can be adopted without the other.
Nothing yet produces an accessibility_string finding; class B detection arrives
at roadmap stage 12 and will use that name.
"""

from dataclasses import dataclass

from ipi_sanitizer.findings import Finding
from ipi_sanitizer.policy.decision import Action, Decision

REMOVAL_REASON = "concealed from the reader and reachable by an extractor"


@dataclass(frozen=True)
class Exemption:
    """A named reason to keep something the detector reported."""

    rule: str
    protects: str
    accepts: str

    @property
    def reason(self) -> str:
        return f"{self.protects} Risk accepted: {self.accepts}"


EXEMPTIONS: tuple[Exemption, ...] = (
    Exemption(
        rule="ocr_text_layer",
        protects=(
            "On a scanned page the invisible OCR layer is the only machine"
            " readable text there is, so removing it leaves no text at all."
        ),
        accepts=(
            "A payload spread across a whole page in the shape of an OCR layer"
            " is not separated from a real one and is kept."
        ),
    ),
    Exemption(
        rule="accessibility_string",
        protects=(
            "/Alt and /ActualText are what a screen reader announces, and"
            " published defenses have already broken accessibility by stripping"
            " them wholesale."
        ),
        accepts=(
            "An accessibility string that contradicts the glyphs it replaces is"
            " kept until the two are compared, which is not yet implemented."
        ),
    ),
)

_BY_RULE = {exemption.rule: exemption for exemption in EXEMPTIONS}


def decide(finding: Finding) -> Decision:
    exemption = _BY_RULE.get(finding.rule)
    if exemption is None:
        return Decision(finding, Action.REMOVE, REMOVAL_REASON)
    return Decision(finding, Action.KEEP, exemption.reason)


def decide_all(findings: tuple[Finding, ...]) -> tuple[Decision, ...]:
    return tuple(decide(finding) for finding in findings)
