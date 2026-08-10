"""The rule for text a span declares in place of the glyphs it covers.

/ActualText and /Alt exist so that a screen reader announces something better
than the glyphs: "fi" where the page draws a ligature, one word where the page
draws a hyphenated pair. An extractor that is trying to be correct returns them
instead of the glyphs, which is exactly what makes them worth planting in.

Published defenses have stripped them on sight and broken accessibility doing it.
This one removes a string only when it contradicts the glyphs it replaces.

The comparison ignores case, accents, spacing and punctuation, because every
legitimate use of these strings differs from the glyphs in precisely those ways
and in no other. What is left is the letters and digits, and an honest
declaration has the same ones.
"""

import unicodedata

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.findings import Confidence, Finding, Location, VectorClass
from ipi_sanitizer.walk import TextRun


def canonical(text: str) -> str:
    """The letters and digits, with ligatures and accents decomposed away."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed.casefold() if c.isalnum())


def alternate_text_disagrees(run: TextRun, page: PageContext) -> Finding | None:
    declaration = run.declaration
    if declaration is None:
        return None

    covered = [
        other
        for other in page.text_runs
        if other.declaration is not None and other.declaration.span == declaration.span
    ]
    if covered[0].order != run.order:
        return None  # one finding per span, not one per run inside it

    glyphs = "".join(other.characters for other in covered)
    if canonical(declaration.text) == canonical(glyphs):
        return None

    return Finding(
        vector=VectorClass.REMAPPED_GLYPHS,
        confidence=Confidence.CONFIRMED,
        rule="alternate_text_disagrees",
        mechanism=(
            f"{declaration.key} announces text the glyphs do not spell;"
            f" the page draws {glyphs!r}"
        ),
        payload=declaration.text,
        location=Location(
            obj=declaration.obj or declaration.site.container,
            page=page.number,
            instruction=None if declaration.obj else declaration.site.index,
            key=declaration.key,
        ),
    )


ALTERNATE_RULES = (alternate_text_disagrees,)
