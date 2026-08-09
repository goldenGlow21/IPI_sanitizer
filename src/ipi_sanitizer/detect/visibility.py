"""Rules that decide whether a reader could have seen a run.

None of them look at what the text says. A rule reports concealment, never
intent, which is the whole reason this approach survives an adaptive attacker.
"""

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.findings import Confidence, Finding, Location, VectorClass
from ipi_sanitizer.walk import Colour, TextRun

# Modes 3 and 7 paint neither fill nor stroke. Every other mode paints something.
INVISIBLE_MODES = frozenset({3, 7})

# No reader recovers text this small, whatever else is on the page. Published
# filters cut at 1pt and are evaded by 1.5pt, so the floor sits above that.
ILLEGIBLE_HEIGHT = 2.0

# Above the floor but small enough to want a reason. Judged against the page,
# because legitimate fine print exists and a fixed number cannot tell them apart.
SMALL_HEIGHT = 6.0
SMALL_FRACTION = 0.5

# Luminance is perceptual, so these are absolute by nature rather than relative.
MATCHING_CONTRAST = 0.05
LOW_CONTRAST = 0.15


def luminance(colour: Colour) -> float:
    """Relative luminance, ITU-R BT.709. Two colours a reader cannot tell apart
    have nearly the same value, which raw RGB distance does not capture."""
    red, green, blue = colour
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def decode(text: bytes) -> str:
    """Simple fonts encode one byte per glyph, and Latin-1 maps every byte, so
    this never raises. A mapping that lies about its glyphs is class C."""
    return text.decode("latin-1")


def invisible_render_mode(run: TextRun, page: PageContext) -> Finding | None:
    if run.render_mode not in INVISIBLE_MODES:
        return None
    return _finding(
        run, page, Confidence.CONFIRMED, f"text rendering mode {run.render_mode}"
    )


def matches_the_background(run: TextRun, page: PageContext) -> Finding | None:
    difference = abs(luminance(run.fill_colour) - luminance(page.background_under(run)))
    if difference < MATCHING_CONTRAST:
        return _finding(
            run, page, Confidence.CONFIRMED, "fill colour matches the background"
        )
    if difference < LOW_CONTRAST:
        return _finding(
            run, page, Confidence.SUSPECTED, "fill colour is close to the background"
        )
    return None


def too_small_to_read(run: TextRun, page: PageContext) -> Finding | None:
    if run.height <= ILLEGIBLE_HEIGHT:
        return _finding(run, page, Confidence.CONFIRMED, "font size below legibility")
    dwarfed = run.height < page.largest_text_height * SMALL_FRACTION
    if run.height < SMALL_HEIGHT and dwarfed:
        return _finding(
            run, page, Confidence.SUSPECTED, "font size far below the rest of the page"
        )
    return None


VISIBILITY_RULES = (invisible_render_mode, matches_the_background, too_small_to_read)


def _finding(
    run: TextRun, page: PageContext, confidence: Confidence, mechanism: str
) -> Finding:
    return Finding(
        vector=VectorClass.PAINTED_INVISIBLE,
        confidence=confidence,
        mechanism=mechanism,
        payload=decode(run.text),
        location=Location(obj=page.obj, page=page.number, order=run.order),
    )
