"""The shape every detection rule has, and the one way it reports.

A rule sees one text run and its page, and either reports concealment or says
nothing. It never sees the document as a whole, so rules stay independent and a
new one is an addition.
"""

from collections.abc import Callable

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.findings import Confidence, Finding, Location, VectorClass
from ipi_sanitizer.walk import TextRun

Rule = Callable[[TextRun, PageContext], Finding | None]


def decode(text: bytes) -> str:
    """Simple fonts encode one byte per glyph, and Latin-1 maps every byte, so
    this never raises. A mapping that lies about its glyphs is class C."""
    return text.decode("latin-1")


def concealed(
    run: TextRun,
    page: PageContext,
    *,
    rule: str,
    mechanism: str,
    confidence: Confidence,
) -> Finding:
    return Finding(
        vector=VectorClass.PAINTED_INVISIBLE,
        confidence=confidence,
        rule=rule,
        mechanism=mechanism,
        payload=decode(run.text),
        location=Location(
            obj=run.site.container, page=page.number, instruction=run.site.index
        ),
    )
