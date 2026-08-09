"""Independent confirmation that text does or does not reach a reader.

A file counts as sanitised only when a parser other than the one that wrote it
can no longer find the payload.
"""

from ipi_sanitizer.verify.extractors import EXTRACTORS, Extractor, Fragment
from ipi_sanitizer.verify.reach import Reach, Sighting, reach, squeeze

__all__ = [
    "EXTRACTORS",
    "Extractor",
    "Fragment",
    "Reach",
    "Sighting",
    "reach",
    "squeeze",
]
