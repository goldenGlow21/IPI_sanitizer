"""Runs the rules over a document and collects what they report.

The engine knows nothing about any individual rule, so adding one is a change to
the registry and nothing else.
"""

import pikepdf

from ipi_sanitizer.detect.context import PageContext, document_context
from ipi_sanitizer.detect.geometry import GEOMETRY_RULES
from ipi_sanitizer.detect.layers import LAYER_RULES
from ipi_sanitizer.detect.rule import DocumentRule, Rule
from ipi_sanitizer.detect.visibility import VISIBILITY_RULES
from ipi_sanitizer.findings import Finding

RULES: tuple[Rule, ...] = VISIBILITY_RULES + GEOMETRY_RULES + LAYER_RULES

# STRUCTURE_RULES stay out of the default until the writer can act on them at
# roadmap stage 13. A report that says a metadata entry was removed while it is
# still in the file is worse than a report that has not looked yet.
DOCUMENT_RULES: tuple[DocumentRule, ...] = ()


def scan_page(page: PageContext, rules: tuple[Rule, ...] = RULES) -> list[Finding]:
    return [
        finding
        for run in page.text_runs
        for rule in rules
        if (finding := rule(run, page)) is not None
    ]


def scan(
    pdf: pikepdf.Pdf,
    rules: tuple[Rule, ...] = RULES,
    document_rules: tuple[DocumentRule, ...] = DOCUMENT_RULES,
) -> list[Finding]:
    """Runs the per run rules over every page, then the per document rules over
    the structure that belongs to no page."""
    found = [
        finding for page in document_context(pdf) for finding in scan_page(page, rules)
    ]
    return found + [finding for rule in document_rules for finding in rule(pdf)]
