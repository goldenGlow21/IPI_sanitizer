"""Runs the rules over a document and collects what they report.

The engine knows nothing about any individual rule, so adding one is a change to
the registry and nothing else.
"""

import pikepdf

from ipi_sanitizer.detect.alternates import ALTERNATE_RULES
from ipi_sanitizer.detect.characters import CHARACTER_RULES
from ipi_sanitizer.detect.context import PageContext, document_context
from ipi_sanitizer.detect.fonts import FONT_RULES
from ipi_sanitizer.detect.geometry import GEOMETRY_RULES
from ipi_sanitizer.detect.layers import LAYER_RULES
from ipi_sanitizer.detect.rule import DocumentRule, Rule
from ipi_sanitizer.detect.structure import STRUCTURE_RULES
from ipi_sanitizer.detect.visibility import VISIBILITY_RULES
from ipi_sanitizer.findings import Finding

RULES: tuple[Rule, ...] = (
    VISIBILITY_RULES + GEOMETRY_RULES + LAYER_RULES + CHARACTER_RULES + ALTERNATE_RULES
)
DOCUMENT_RULES: tuple[DocumentRule, ...] = STRUCTURE_RULES + FONT_RULES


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
    pages = document_context(pdf)
    found = [finding for page in pages for finding in scan_page(page, rules)]
    return found + [finding for rule in document_rules for finding in rule(pdf, pages)]
