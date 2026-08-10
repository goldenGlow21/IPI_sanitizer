"""Rules about how a run was painted: with no ink, with the wrong colour, or too
small to read.

None of them look at what the text says. A rule reports concealment, never
intent, which is the whole reason this approach survives an adaptive attacker.
"""

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.detect.rule import concealed
from ipi_sanitizer.findings import Confidence, Finding
from ipi_sanitizer.walk import Colour, TextRun

# Modes 3 and 7 paint neither fill nor stroke. Every other mode paints something.
INVISIBLE_MODES = frozenset({3, 7})

# A scanned page carries an invisible mode 3 layer produced by OCR, and on such a
# page it is the only machine readable text there is. It differs from an injected
# run by covering the page: many lines, spread from top to bottom. An attacker
# who shapes a payload that way is not separated from OCR by this test, which is
# why the finding it produces is rated Suspected.
MIN_OCR_LAYER_RUNS = 8
OCR_LAYER_COVERAGE = 0.5

# No reader recovers text this small, whatever else is on the page. Published
# filters cut at 1pt and are evaded by 1.5pt, so the floor sits above that.
ILLEGIBLE_HEIGHT = 2.0

# There is no rule for text above that floor but still small. One was tried and
# withdrawn: on sixteen real papers it reported 7188 footnote markers and maths
# superscripts and not one payload. Small text is ordinary, and nothing in the
# file separates a 4pt subscript from a 4pt injection.

# Luminance is perceptual, so these are absolute by nature rather than relative.
MATCHING_CONTRAST = 0.05
LOW_CONTRAST = 0.15

TRANSPARENT_ALPHA = 0.05


def luminance(colour: Colour) -> float:
    """Relative luminance, ITU-R BT.709. Two colours a reader cannot tell apart
    have nearly the same value, which raw RGB distance does not capture."""
    red, green, blue = colour
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def looks_like_an_ocr_layer(page: PageContext) -> bool:
    invisible = [run for run in page.text_runs if run.render_mode in INVISIBLE_MODES]
    if len(invisible) < MIN_OCR_LAYER_RUNS:
        return False
    baselines = [run.origin[1] for run in invisible]
    page_height = page.crop_box.y1 - page.crop_box.y0
    if page_height <= 0:
        return False
    return (max(baselines) - min(baselines)) / page_height >= OCR_LAYER_COVERAGE


def invisible_render_mode(run: TextRun, page: PageContext) -> Finding | None:
    if run.render_mode not in INVISIBLE_MODES:
        return None
    if looks_like_an_ocr_layer(page):
        return concealed(
            run,
            page,
            rule="ocr_text_layer",
            mechanism=(
                "text rendering mode 3 spread across the page, which is what a"
                " scanned document's OCR layer looks like"
            ),
            confidence=Confidence.SUSPECTED,
        )
    return concealed(
        run,
        page,
        rule="invisible_render_mode",
        mechanism=f"text rendering mode {run.render_mode}",
        confidence=Confidence.CONFIRMED,
    )


def fully_transparent(run: TextRun, page: PageContext) -> Finding | None:
    """Zero fill alpha hides the glyphs whatever colour the page behind them is,
    so a contrast check alone would pass this."""
    if run.fill_alpha > TRANSPARENT_ALPHA:
        return None
    return concealed(
        run,
        page,
        rule="fully_transparent",
        mechanism="fill alpha of zero",
        confidence=Confidence.CONFIRMED,
    )


def matches_the_background(run: TextRun, page: PageContext) -> Finding | None:
    """Silent when either colour is unknown. Saying two colours match when one of
    them was guessed is how a confirmed finding becomes a false one."""
    background = page.background_under(run)
    if run.fill_colour is None or background is None:
        return None
    difference = abs(luminance(run.fill_colour) - luminance(background))
    if difference < MATCHING_CONTRAST:
        return concealed(
            run,
            page,
            rule="matches_the_background",
            mechanism="fill colour matches the background",
            confidence=Confidence.CONFIRMED,
        )
    if difference < LOW_CONTRAST:
        return concealed(
            run,
            page,
            rule="low_contrast",
            mechanism="fill colour is close to the background",
            confidence=Confidence.SUSPECTED,
        )
    return None


def too_small_to_read(run: TextRun, page: PageContext) -> Finding | None:
    if run.height <= ILLEGIBLE_HEIGHT:
        return concealed(
            run,
            page,
            rule="too_small_to_read",
            mechanism="font size below legibility",
            confidence=Confidence.CONFIRMED,
        )
    return None


VISIBILITY_RULES = (
    invisible_render_mode,
    fully_transparent,
    matches_the_background,
    too_small_to_read,
)
