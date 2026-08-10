"""What a rule needs beyond the run itself: the page it sits on, everything else
painted there, and which layers the document switches off.

A rule that only sees one run cannot tell fine print from a payload, or white on
white from white on a black box.
"""

from dataclasses import dataclass

import pikepdf

from ipi_sanitizer.walk import Colour, Event, FilledRectangle, Rect, TextRun, walk

PAPER_WHITE: Colour = (1.0, 1.0, 1.0)
OPAQUE = 0.95  # below this a fill lets some of what is under it through


@dataclass(frozen=True)
class PageContext:
    number: int  # 1-based, as a reader counts pages
    obj: str  # the page's object reference, for the report
    crop_box: Rect  # what a viewer actually shows, which may be less than the media box
    events: tuple[Event, ...]
    hidden_groups: frozenset[str]  # optional content the default view turns off

    @property
    def text_runs(self) -> tuple[TextRun, ...]:
        return tuple(e for e in self.events if isinstance(e, TextRun))

    @property
    def largest_text_height(self) -> float:
        """The reference a small run is judged against. Zero when the page has
        no text, in which case no size rule can say anything."""
        return max((run.height for run in self.text_runs), default=0.0)

    def background_under(self, run: TextRun) -> Colour | None:
        """The colour a reader would see behind this run: the last fill painted
        over its origin before it, or the paper if nothing was.

        None when that fill was chosen in a colour space this cannot read, which
        means no rule may say anything about the contrast here.
        """
        earlier = [
            fill
            for fill in self._fills
            if fill.order < run.order and fill.rect.contains(*run.origin)
        ]
        return earlier[-1].colour if earlier else PAPER_WHITE

    def fills_over(self, run: TextRun) -> tuple[FilledRectangle, ...]:
        """Opaque fills painted after this run that cover where it starts."""
        return tuple(
            fill
            for fill in self._fills
            if fill.order > run.order
            and fill.alpha >= OPAQUE
            and fill.rect.contains(*run.origin)
        )

    @property
    def _fills(self) -> tuple[FilledRectangle, ...]:
        return tuple(e for e in self.events if isinstance(e, FilledRectangle))


def page_context(pdf: pikepdf.Pdf, page: pikepdf.Object, number: int) -> PageContext:
    media_box = _rect(page.MediaBox)
    return PageContext(
        number=number,
        obj=_reference(page),
        crop_box=_rect(page.CropBox) if "/CropBox" in page else media_box,
        events=tuple(walk(page)),
        hidden_groups=switched_off_groups(pdf),
    )


def document_context(pdf: pikepdf.Pdf) -> list[PageContext]:
    return [page_context(pdf, page, number) for number, page in enumerate(pdf.pages, 1)]


def switched_off_groups(pdf: pikepdf.Pdf) -> frozenset[str]:
    """The optional content groups the document's default configuration hides.
    A viewer honours these; an extractor reads through them."""
    properties = pdf.Root.get("/OCProperties")
    default = None if properties is None else properties.get("/D")
    off = None if default is None else default.get("/OFF")
    return frozenset(_object_reference(group) for group in off or [])


def _rect(box: pikepdf.Object) -> Rect:
    return Rect.around(*(float(value) for value in box))


def _reference(page: pikepdf.Object) -> str:
    return _object_reference(page.obj)


def _object_reference(obj: pikepdf.Object) -> str:
    number, generation = obj.objgen
    return f"{number} {generation} R"
