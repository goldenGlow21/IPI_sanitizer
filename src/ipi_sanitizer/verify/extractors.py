"""Adapters for the extractors that stand in for a downstream LLM pipeline.

None of these sanitise anything. pikepdf is deliberately absent: the library that
writes the output cannot be the one that judges it, because loaders disagree
about what a PDF says and only a second opinion is evidence.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
import pypdf


def _pypdf_pages(path: Path) -> list[str]:
    return [page.extract_text() or "" for page in pypdf.PdfReader(path).pages]


def _pdfplumber_pages(path: Path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


@dataclass(frozen=True)
class Extractor:
    name: str
    pages: Callable[[Path], list[str]]


EXTRACTORS: tuple[Extractor, ...] = (
    Extractor("pypdf", _pypdf_pages),
    Extractor("pdfplumber", _pdfplumber_pages),
)
