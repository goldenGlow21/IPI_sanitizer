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
REWRITE_REASON = (
    "the characters that do the concealing go and the visible text around them"
    " stays, because removing the whole run would take readable words with it"
)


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
    Exemption(
        rule="unverifiable_font",
        protects=(
            "A font whose glyphs the file does not describe may be mapping its"
            " codes perfectly honestly, and dropping that mapping would leave"
            " text nobody can read, on no evidence that anything is wrong."
        ),
        accepts=(
            "A font that cannot be checked is left in place, so a mapping that"
            " does lie is kept along with the ones that do not."
        ),
    ),
    Exemption(
        rule="borrowed_letters",
        protects=(
            "Letters taken from another alphabet are visible and legible, and"
            " nothing here can tell which script the author meant, so replacing"
            " them would corrupt ordinary multilingual text."
        ),
        accepts=(
            "A word spelled with substituted letters is left as it stands. It"
            " defeats a keyword filter, which this project does not use, so"
            " nothing here is bypassed by it."
        ),
    ),
)

_BY_RULE = {exemption.rule: exemption for exemption in EXEMPTIONS}


def decide(finding: Finding) -> Decision:
    """A finding that carries a replacement can be repaired in place; anything
    else is removed whole. Exemptions win over both."""
    exemption = _BY_RULE.get(finding.rule)
    if exemption is not None:
        return Decision(finding, Action.KEEP, exemption.reason)
    if finding.replacement is not None:
        return Decision(finding, Action.REWRITE, REWRITE_REASON)
    return Decision(finding, Action.REMOVE, REMOVAL_REASON)


def decide_all(findings: tuple[Finding, ...]) -> tuple[Decision, ...]:
    return tuple(decide(finding) for finding in findings)
