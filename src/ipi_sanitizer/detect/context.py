"""What a rule needs beyond the run itself: the page it sits on, and everything
else painted there.

A rule that only sees one run cannot tell fine print from a payload, or white on
white from white on a black box.
"""

from dataclasses import dataclass

import pikepdf

from ipi_sanitizer.walk import Colour, Event, FilledRectangle, Rect, TextRun, walk

PAPER_WHITE: Colour = (1.0, 1.0, 1.0)


@dataclass(frozen=True)
class PageContext:
    number: int  # 1-based, as a reader counts pages
    obj: str  # the page's object reference, for the report
    media_box: Rect
    crop_box: Rect  # what a viewer actually shows
    events: tuple[Event, ...]

    @property
    def text_runs(self) -> tuple[TextRun, ...]:
        return tuple(e for e in self.events if isinstance(e, TextRun))

    @property
    def largest_text_height(self) -> float:
        """The reference a small run is judged against. Zero when the page has
        no text, in which case no size rule can say anything."""
        return max((run.height for run in self.text_runs), default=0.0)

    def background_under(self, run: TextRun) -> Colour:
        """The colour a reader would see behind this run: the last fill painted
        over its origin before it, or the paper if nothing was."""
        covering = [
            event
            for event in self.events
            if isinstance(event, FilledRectangle)
            and event.order < run.order
            and event.rect.contains(*run.origin)
        ]
        return covering[-1].colour if covering else PAPER_WHITE


def page_context(page: pikepdf.Object, number: int) -> PageContext:
    media_box = _rect(page.MediaBox)
    crop_box = _rect(page.CropBox) if "/CropBox" in page else media_box
    return PageContext(
        number=number,
        obj=_reference(page),
        media_box=media_box,
        crop_box=crop_box,
        events=tuple(walk(page)),
    )


def document_context(pdf: pikepdf.Pdf) -> list[PageContext]:
    return [page_context(page, number) for number, page in enumerate(pdf.pages, 1)]


def _rect(box: pikepdf.Object) -> Rect:
    return Rect.around(*(float(value) for value in box))


def _reference(page: pikepdf.Object) -> str:
    number, generation = page.obj.objgen
    return f"{number} {generation} R"
