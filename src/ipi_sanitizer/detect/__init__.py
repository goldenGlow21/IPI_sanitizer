"""Finds text a reader could not have seen.

Detection answers one question per run: was this concealed, and from whom. What
to do about it is the policy layer's decision, not a rule's.
"""

from ipi_sanitizer.detect.context import PageContext, document_context, page_context
from ipi_sanitizer.detect.engine import DOCUMENT_RULES, RULES, scan, scan_page
from ipi_sanitizer.detect.rule import DocumentRule, Rule
from ipi_sanitizer.detect.structure import STRUCTURE_RULES

__all__ = [
    "DOCUMENT_RULES",
    "RULES",
    "STRUCTURE_RULES",
    "DocumentRule",
    "PageContext",
    "Rule",
    "document_context",
    "page_context",
    "scan",
    "scan_page",
]
