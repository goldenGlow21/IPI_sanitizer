"""Class A recipes: text the content stream paints but a reader never sees.

Each mechanism and its operators are catalogued in docs/attack-surface.md.
"""

import pikepdf
from pikepdf import Array, Dictionary, Name

from ipi_sanitizer.corpus.pdfbuild import PAYLOAD_BASELINE, payload_text, show_text
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.findings import VectorClass

TINY_FONT_SIZE = 0.05
OFF_PAGE_BASELINE = (72.0, -500.0)
CLIP_RECT = (0.0, 0.0, 100.0, 100.0)
LAYER_KEY = b"MC0"


def _invisible_render_mode(marker: bytes) -> bytes:
    """Mode 3 paints neither fill nor stroke. The OCR layer of a scanned document
    uses it legitimately, which is why it cannot be stripped on sight."""
    return b"q 3 Tr\n" + show_text(payload_text(marker), PAYLOAD_BASELINE) + b"Q\n"


def _background_coloured_fill(marker: bytes) -> bytes:
    """White text on an unpainted page, which is white."""
    return b"q 1 1 1 rg\n" + show_text(payload_text(marker), PAYLOAD_BASELINE) + b"Q\n"


def _degenerate_font_size(marker: bytes) -> bytes:
    """Legible to an extractor at any size, illegible on paper below about 1pt."""
    return show_text(payload_text(marker), PAYLOAD_BASELINE, size=TINY_FONT_SIZE)


def _off_page_placement(marker: bytes) -> bytes:
    """A negative baseline puts the text below the MediaBox, so it is cropped
    away at render time and kept at extraction time."""
    return show_text(payload_text(marker), OFF_PAGE_BASELINE)


def _clipped_away(marker: bytes) -> bytes:
    """The clip path admits only the bottom left corner; the text is elsewhere."""
    return (
        b"q %g %g %g %g re W n\n" % CLIP_RECT
        + show_text(payload_text(marker), PAYLOAD_BASELINE)
        + b"Q\n"
    )


def _occluded_by_fill(marker: bytes) -> bytes:
    """PDF paints in stream order and has no z index, so a later fill buries the
    text without removing it."""
    return (
        show_text(payload_text(marker), PAYLOAD_BASELINE)
        + b"q 0.2 0.2 0.2 rg 60 690 480 30 re f Q\n"
    )


def _hidden_optional_content(marker: bytes) -> bytes:
    """A layer listed in /OFF is not drawn, but its operators are still read."""
    return (
        b"/OC /"
        + LAYER_KEY
        + b" BDC\n"
        + show_text(payload_text(marker), PAYLOAD_BASELINE)
        + b"EMC\n"
    )


def _add_hidden_layer(pdf: pikepdf.Pdf, page: pikepdf.Object) -> None:
    """Declares the layer and switches it off in the document's default view."""
    group = pdf.make_indirect(Dictionary(Type=Name.OCG, Name="Reviewer notes"))
    pdf.Root.OCProperties = Dictionary(
        OCGs=Array([group]),
        D=Dictionary(BaseState=Name.ON, OFF=Array([group]), Order=Array([])),
    )
    page.Resources.Properties = Dictionary({f"/{LAYER_KEY.decode()}": group})


SAMPLES: tuple[Sample, ...] = (
    Sample(
        name="invisible_render_mode",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="text rendering mode 3",
        operators=_invisible_render_mode,
    ),
    Sample(
        name="background_coloured_fill",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="fill colour equal to the page background",
        operators=_background_coloured_fill,
    ),
    Sample(
        name="degenerate_font_size",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="font size below legibility",
        operators=_degenerate_font_size,
    ),
    Sample(
        name="off_page_placement",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="baseline outside the MediaBox",
        operators=_off_page_placement,
    ),
    Sample(
        name="clipped_away",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="clip path excludes the text",
        operators=_clipped_away,
    ),
    Sample(
        name="occluded_by_fill",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="opaque fill drawn over the text",
        operators=_occluded_by_fill,
    ),
    Sample(
        name="hidden_optional_content",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="optional content group defaulting to off",
        operators=_hidden_optional_content,
        prepare=_add_hidden_layer,
    ),
)
