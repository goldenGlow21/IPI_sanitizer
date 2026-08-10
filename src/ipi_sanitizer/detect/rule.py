"""The shape every detection rule has, and the one way it reports.

A rule sees one text run and its page, and either reports concealment or says
nothing. It never sees the document as a whole, so rules stay independent and a
new one is an addition.
"""

from collections.abc import Callable

import pikepdf

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.findings import Confidence, Finding, Location, VectorClass
from ipi_sanitizer.walk import TextRun

Rule = Callable[[TextRun, PageContext], Finding | None]

# Class B has no text run to hang a rule on, so its rules read the document
# structure directly and report however many entries they find. They are handed
# the pages as already walked, because deciding whether a string is concealed
# often means asking whether the same words are on a page.
DocumentRule = Callable[[pikepdf.Pdf, list[PageContext]], list[Finding]]


def concealed(
    run: TextRun,
    page: PageContext,
    *,
    rule: str,
    mechanism: str,
    confidence: Confidence,
    vector: VectorClass = VectorClass.PAINTED_INVISIBLE,
    replacement: bytes | None = None,
) -> Finding:
    return Finding(
        vector=vector,
        confidence=confidence,
        rule=rule,
        mechanism=mechanism,
        payload=run.characters,
        location=Location(
            obj=run.site.container, page=page.number, instruction=run.site.index
        ),
        replacement=replacement,
    )


def outside_the_stream(
    *,
    rule: str,
    mechanism: str,
    payload: str,
    obj: str,
    key: str,
    page: int | None = None,
) -> Finding:
    """A class B finding. No page paints this, so it is concealed by
    construction and there is no threshold to weigh."""
    return Finding(
        vector=VectorClass.OUTSIDE_CONTENT_STREAM,
        confidence=Confidence.CONFIRMED,
        rule=rule,
        mechanism=mechanism,
        payload=payload,
        location=Location(obj=obj, page=page, key=key),
    )
