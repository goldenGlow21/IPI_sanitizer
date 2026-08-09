"""Rules about content the document itself switches off.

An optional content group is a layer. A viewer honours the document's default
configuration and skips a group listed in /OFF; an extractor reads straight
through it. The group may be entered by marked content on the page or carried on
a form XObject's own /OC entry.
"""

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.detect.rule import concealed
from ipi_sanitizer.findings import Confidence, Finding
from ipi_sanitizer.walk import TextRun


def in_a_switched_off_layer(run: TextRun, page: PageContext) -> Finding | None:
    if not set(run.optional_content) & page.hidden_groups:
        return None
    return concealed(
        run,
        page,
        rule="in_a_switched_off_layer",
        mechanism="optional content group switched off by default",
        confidence=Confidence.CONFIRMED,
    )


LAYER_RULES = (in_a_switched_off_layer,)
