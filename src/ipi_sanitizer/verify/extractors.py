"""Adapters for the extractors that stand in for a downstream LLM pipeline.

A document loader hands a model more than the page text: the metadata, the
annotations, the bookmarks, the attachments. Each of those is a channel here,
because a payload that reaches any one of them reaches the model.

None of these sanitise anything. pikepdf is deliberately absent: the library that
writes the output cannot be the one that judges it.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
import pypdf

ANNOTATION_KEYS = ("/Contents", "/TU", "/V", "/DV", "/T")


@dataclass(frozen=True)
class Fragment:
    """A piece of text a loader would hand to a model, and where it came from."""

    channel: str
    page: int | None
    text: str


@dataclass(frozen=True)
class Extractor:
    name: str
    fragments: Callable[[Path], list[Fragment]]


def _pypdf_fragments(path: Path) -> list[Fragment]:
    reader = pypdf.PdfReader(path)
    found = [
        Fragment("page text", number, page.extract_text() or "")
        for number, page in enumerate(reader.pages, 1)
    ]
    if reader.metadata:
        found += [
            Fragment("document info", None, str(value))
            for value in reader.metadata.values()
        ]
    if reader.xmp_metadata is not None:
        found.append(Fragment("xmp", None, reader.xmp_metadata.rdf_root.toxml()))
    for number, page in enumerate(reader.pages, 1):
        for annotation in page.annotations or []:
            found += _annotation_fragments(annotation.get_object(), number)
    found += [
        Fragment("outline", None, str(entry.title))
        for entry in reader.outline
        if hasattr(entry, "title")
    ]
    found += [
        Fragment("attachment", None, f"{name} {content.decode('latin-1')}")
        for name, contents in reader.attachments.items()
        for content in contents
    ]
    return found


def _annotation_fragments(annotation: object, page: int) -> list[Fragment]:
    return [
        Fragment("annotation", page, str(annotation[key]))
        for key in ANNOTATION_KEYS
        if key in annotation
    ]


def _pdfplumber_fragments(path: Path) -> list[Fragment]:
    with pdfplumber.open(path) as pdf:
        found = [
            Fragment("page text", number, page.extract_text() or "")
            for number, page in enumerate(pdf.pages, 1)
        ]
        found += [
            Fragment("document info", None, str(value))
            for value in (pdf.metadata or {}).values()
        ]
        for number, page in enumerate(pdf.pages, 1):
            found += [
                Fragment("annotation", number, str(annotation))
                for annotation in page.annots or []
            ]
        return found


EXTRACTORS: tuple[Extractor, ...] = (
    Extractor("pypdf", _pypdf_fragments),
    Extractor("pdfplumber", _pdfplumber_fragments),
)
