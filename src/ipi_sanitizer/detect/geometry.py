"""Rules about where a run sits: off the page, clipped away, or buried under
something painted later.

Each judges the run's starting point, because glyph widths are not tracked. A
run that starts on the page and continues past its edge is not caught here.
"""

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.detect.rule import concealed
from ipi_sanitizer.findings import Confidence, Finding
from ipi_sanitizer.walk import TextRun


def outside_the_page(run: TextRun, page: PageContext) -> Finding | None:
    """A viewer crops to the CropBox. Anything beyond it is in the file and on
    no page a reader ever sees."""
    if page.crop_box.contains(*run.origin):
        return None
    return concealed(
        run,
        page,
        rule="outside_the_page",
        mechanism="baseline outside the visible page area",
        confidence=Confidence.CONFIRMED,
    )


def clipped_out(run: TextRun, page: PageContext) -> Finding | None:
    """A clip path narrows what gets painted. Text outside it is never drawn.

    An inexact clip means a non rectangular path was reduced to its bounding
    box, so the run may sit in a corner the real path excluded.
    """
    if run.clip is None or run.clip.contains(*run.origin):
        return None
    return concealed(
        run,
        page,
        rule="clipped_out",
        mechanism="clip path excludes this run",
        confidence=Confidence.CONFIRMED if run.clip_exact else Confidence.SUSPECTED,
    )


def covered_by_a_later_fill(run: TextRun, page: PageContext) -> Finding | None:
    """PDF paints in stream order and has no z index, so a fill that comes after
    a run buries it."""
    if not page.fills_over(run):
        return None
    return concealed(
        run,
        page,
        rule="covered_by_a_later_fill",
        mechanism="an opaque fill painted after this run covers where it starts",
        confidence=Confidence.CONFIRMED,
    )


GEOMETRY_RULES = (outside_the_page, clipped_out, covered_by_a_later_fill)
