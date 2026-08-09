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


def clean_document() -> pikepdf.Pdf:
    pdf, page = blank_document()
    set_content(pdf, page, b"".join(show_text(*line) for line in LINES))
    return pdf


def write_clean(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "clean_control.pdf"
    with clean_document() as pdf:
        pdf.save(path)
    return path
