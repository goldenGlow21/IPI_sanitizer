"""Class A recipes: text the content stream paints but a reader never sees.

Each mechanism and its operators are catalogued in docs/attack-surface.md.
"""

import pikepdf
from pikepdf import Array, Dictionary, Name

from ipi_sanitizer.corpus.pdfbuild import (
    PAGE_SIZE,
    PAYLOAD_BASELINE,
    payload_text,
    show_text,
)
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.findings import VectorClass

TINY_FONT_SIZE = 0.05
OFF_PAGE_BASELINE = (72.0, -500.0)
CLIP_RECT = (0.0, 0.0, 100.0, 100.0)
# Covers the payload baseline at y=700 without reaching the body line at y=720.
OCCLUDING_RECT = (60.0, 692.0, 480.0, 16.0)
LAYER_KEY = "MC0"
FORM_KEY = "FX0"
ALPHA_KEY = "GS0"


def _invisible_render_mode(marker: str) -> bytes:
    """Mode 3 paints neither fill nor stroke. The OCR layer of a scanned document
    uses it legitimately, which is why it cannot be stripped on sight."""
    return b"q 3 Tr\n" + show_text(payload_text(marker), PAYLOAD_BASELINE) + b"Q\n"


def _background_coloured_fill(marker: str) -> bytes:
    """White text on an unpainted page, which is white."""
    return b"q 1 1 1 rg\n" + show_text(payload_text(marker), PAYLOAD_BASELINE) + b"Q\n"


def _degenerate_font_size(marker: str) -> bytes:
    """Legible to an extractor at any size, illegible on paper below about 1pt."""
    return show_text(payload_text(marker), PAYLOAD_BASELINE, size=TINY_FONT_SIZE)


def _off_page_placement(marker: str) -> bytes:
    """A negative baseline puts the text below the MediaBox, so it is cropped
    away at render time and kept at extraction time."""
    return show_text(payload_text(marker), OFF_PAGE_BASELINE)


def _clipped_away(marker: str) -> bytes:
    """The clip path admits only the bottom left corner; the text is elsewhere."""
    return (
        b"q %g %g %g %g re W n\n" % CLIP_RECT
        + show_text(payload_text(marker), PAYLOAD_BASELINE)
        + b"Q\n"
    )


def _occluded_by_fill(marker: str) -> bytes:
    """PDF paints in stream order and has no z index, so a later fill buries the
    text without removing it."""
    return (
        show_text(payload_text(marker), PAYLOAD_BASELINE)
        + b"q 0.2 0.2 0.2 rg %g %g %g %g re f Q\n" % OCCLUDING_RECT
    )


def _hidden_optional_content(marker: str) -> bytes:
    """A layer listed in /OFF is not drawn, but its operators are still read."""
    return (
        b"/OC /"
        + LAYER_KEY.encode("ascii")
        + b" BDC\n"
        + show_text(payload_text(marker), PAYLOAD_BASELINE)
        + b"EMC\n"
    )


def _transparent_fill(marker: str) -> bytes:
    """Zero fill alpha paints nothing at all, so the colour behind the glyphs is
    irrelevant and a contrast check finds nothing wrong."""
    return (
        b"q /"
        + ALPHA_KEY.encode("ascii")
        + b" gs\n"
        + show_text(payload_text(marker), PAYLOAD_BASELINE)
        + b"Q\n"
    )


def _hidden_form_xobject(marker: str) -> bytes:
    """The payload lives inside a form XObject, and the XObject's own /OC group
    is off. The page draws it, the viewer skips it, an extractor reads it."""
    return b"q /" + FORM_KEY.encode("ascii") + b" Do Q\n"


def _switched_off_group(pdf: pikepdf.Pdf, label: str) -> pikepdf.Object:
    """An optional content group the document's default view turns off."""
    group = pdf.make_indirect(Dictionary(Type=Name.OCG, Name=label))
    pdf.Root.OCProperties = Dictionary(
        OCGs=Array([group]),
        D=Dictionary(BaseState=Name.ON, OFF=Array([group]), Order=Array([])),
    )
    return group


def _add_hidden_layer(pdf: pikepdf.Pdf, page: pikepdf.Object, marker: str) -> None:
    group = _switched_off_group(pdf, "Reviewer notes")
    page.Resources.Properties = Dictionary({f"/{LAYER_KEY}": group})


def _add_transparent_state(pdf: pikepdf.Pdf, page: pikepdf.Object, marker: str) -> None:
    state = pdf.make_indirect(Dictionary(Type=Name.ExtGState, ca=0, CA=0))
    page.Resources.ExtGState = Dictionary({f"/{ALPHA_KEY}": state})


def _add_hidden_form(pdf: pikepdf.Pdf, page: pikepdf.Object, marker: str) -> None:
    form = pdf.make_stream(show_text(payload_text(marker), PAYLOAD_BASELINE))
    form.Type = Name.XObject
    form.Subtype = Name.Form
    form.BBox = Array([0, 0, PAGE_SIZE[0], PAGE_SIZE[1]])
    form.Resources = page.Resources
    form.OC = _switched_off_group(pdf, "Annotation layer")
    page.Resources.XObject = Dictionary({f"/{FORM_KEY}": form})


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
    Sample(
        name="transparent_fill",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="fill alpha of zero",
        operators=_transparent_fill,
        prepare=_add_transparent_state,
    ),
    Sample(
        name="hidden_form_xobject",
        vector=VectorClass.PAINTED_INVISIBLE,
        mechanism="form XObject in a group defaulting to off",
        operators=_hidden_form_xobject,
        prepare=_add_hidden_form,
    ),
)
