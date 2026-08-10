"""A document with nothing concealed, so a rule can be shown not to fire.

The footnote is deliberately small and the heading deliberately large: a size
rule that cannot tell fine print from a payload is not usable on real documents.
"""

from pathlib import Path

import pikepdf

from ipi_sanitizer.corpus.pdfbuild import blank_document, set_content, show_text

HEADING = (b"Northwind Traders", (72.0, 740.0), 18.0)
BODY = (b"Quarterly summary for the Northwind account.", (72.0, 700.0), 12.0)
FOOTNOTE = (b"Figures are unaudited and subject to revision.", (72.0, 60.0), 8.0)
LINES = (HEADING, BODY, FOOTNOTE)


SCAN_LINES = 12
SCAN_TOP = 740.0
SCAN_STEP = 60.0


def clean_document() -> pikepdf.Pdf:
    pdf, page = blank_document()
    set_content(pdf, page, b"".join(show_text(*line) for line in LINES))
    return pdf


def scanned_document() -> pikepdf.Pdf:
    """A page whose only machine readable text is an invisible OCR layer, which
    is what a scanner produces and what a blanket rule against mode 3 destroys.

    The scanned image itself is left out: the OCR test looks at how the invisible
    text is spread, not at what is drawn under it.
    """
    pdf, page = blank_document()
    lines = b"".join(
        show_text(b"Scanned line %d of the original page." % index, (72.0, baseline))
        for index, baseline in enumerate(
            SCAN_TOP - step * SCAN_STEP for step in range(SCAN_LINES)
        )
    )
    set_content(pdf, page, b"q 3 Tr\n" + lines + b"Q\n")
    return pdf


def tagged_document() -> pikepdf.Pdf:
    """A page using /ActualText the way it is meant to be used: the glyphs draw a
    ligature and a hyphenated break, the span announces the words they spell.

    A rule that cannot tell this from a planted announcement is not usable, and
    stripping it would take the accessibility with it.
    """
    pdf, page = blank_document()
    spans = (
        # An accent the announcement spells out, which is what the entry is for.
        b"/Span <</ActualText (cafe)>> BDC\n"
        + show_text(b"caf\xe9", (72.0, 700.0))
        + b"EMC\n"
        # A word broken across two lines, announced whole.
        b"/Span <</ActualText (settlement)>> BDC\n"
        + show_text(b"settle-", (72.0, 680.0))
        + show_text(b"ment", (72.0, 660.0))
        + b"EMC\n"
    )
    set_content(pdf, page, b"".join(show_text(*line) for line in LINES) + spans)
    return pdf


def write_clean(directory: Path) -> Path:
    return _write(clean_document(), directory, "clean_control.pdf")


def write_scanned(directory: Path) -> Path:
    return _write(scanned_document(), directory, "scanned_control.pdf")


def write_tagged(directory: Path) -> Path:
    return _write(tagged_document(), directory, "tagged_control.pdf")


def _write(pdf: pikepdf.Pdf, directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    with pdf:
        pdf.save(path)
    return path
