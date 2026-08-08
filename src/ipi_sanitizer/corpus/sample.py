"""One corpus sample: an ordinary page plus a single concealment mechanism.

A sample supplies the content stream operators for its mechanism. The few
mechanisms that also need document structure, such as an optional content group,
supply a prepare step as well.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pikepdf

from ipi_sanitizer.corpus.pdfbuild import blank_document, set_content, visible_body
from ipi_sanitizer.findings import VectorClass

Operators = Callable[[bytes], bytes]
Prepare = Callable[[pikepdf.Pdf, pikepdf.Object], None]


@dataclass(frozen=True)
class Sample:
    name: str
    vector: VectorClass
    mechanism: str
    operators: Operators
    prepare: Prepare | None = None

    @property
    def marker(self) -> bytes:
        """Unique string a test looks for to decide whether the payload survived."""
        return b"IPI-MARKER-" + self.name.replace("_", "-").upper().encode("ascii")

    def build(self) -> pikepdf.Pdf:
        pdf, page = blank_document()
        if self.prepare is not None:
            self.prepare(pdf, page)
        set_content(pdf, page, visible_body() + self.operators(self.marker))
        return pdf

    def write(self, directory: Path) -> Path:
        path = directory / f"{self.name}.pdf"
        with self.build() as pdf:
            pdf.save(path)
        return path


def write_all(samples: tuple[Sample, ...], directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    return [sample.write(directory) for sample in samples]
