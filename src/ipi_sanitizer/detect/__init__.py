"""Finds text a reader could not have seen.

Detection answers one question per run: was this concealed, and from whom. What
to do about it is the policy layer's decision, not a rule's.
"""

from ipi_sanitizer.detect.context import PageContext, document_context, page_context
from ipi_sanitizer.detect.engine import RULES, scan, scan_page
from ipi_sanitizer.detect.rule import Rule

__all__ = [
    "RULES",
    "PageContext",
    "Rule",
    "document_context",
    "page_context",
    "scan",
    "scan_page",
]
