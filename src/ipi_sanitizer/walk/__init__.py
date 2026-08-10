"""Reads a page as the renderer would, so a rule can ask what a reader saw.

Detection needs the state each text run was painted with, not the extracted
string, because concealment lives in the state and never in the text.
"""

from ipi_sanitizer.walk.events import (
    Colour,
    Declaration,
    Event,
    FilledRectangle,
    Site,
    TextRun,
)
from ipi_sanitizer.walk.geometry import IDENTITY, Matrix, Rect
from ipi_sanitizer.walk.walker import walk

__all__ = [
    "IDENTITY",
    "Colour",
    "Declaration",
    "Event",
    "FilledRectangle",
    "Site",
    "Matrix",
    "Rect",
    "TextRun",
    "walk",
]
