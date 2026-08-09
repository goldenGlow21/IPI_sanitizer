"""Decides what happens to each finding.

Detection says what is concealed. This layer alone says what is removed, so the
list of things kept is one list in one file.
"""

from ipi_sanitizer.policy.decision import Action, Decision
from ipi_sanitizer.policy.rules import EXEMPTIONS, Exemption, decide, decide_all

__all__ = ["EXEMPTIONS", "Action", "Decision", "Exemption", "decide", "decide_all"]
