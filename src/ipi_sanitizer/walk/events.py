"""What the walker reports, in the order the page paints it.

Order matters because PDF has no z index: a fill that appears after a text run
covers it. Every class A rule is a predicate over these.
"""

from dataclasses import dataclass

from ipi_sanitizer.walk.geometry import Rect

Colour = tuple[float, float, float]


@dataclass(frozen=True)
class Site:
    """Where an operator physically sits, which is all a rewriter needs to take
    it out: the stream that holds it and its position in that stream."""

    container: str  # object reference of the page or form XObject
    index: int


@dataclass(frozen=True)
class Declaration:
    """Text a marked content span says stands in place of the glyphs inside it.

    /ActualText and /Alt exist so a screen reader can announce something better
    than the glyphs, and an extractor that is trying to be correct returns them
    instead of the glyphs. That makes them the one place where a page can read
    one way and extract another with nothing hidden at all.
    """

    span: int  # runs sharing this number are covered by the same declaration
    key: str  # /ActualText or /Alt
    text: str
    site: Site  # the BDC that declared it
    obj: str | None  # the properties dictionary, when it has its own object


@dataclass(frozen=True)
class TextRun:
    """One text showing operator with the state that decides whether a reader
    could have seen it."""

    order: int
    site: Site
    text: bytes  # the codes the operator shows
    characters: str  # what those codes mean, which is what an extractor returns
    code_width: int  # bytes per code, so an edit can work in code space
    origin: tuple[float, float]  # device space, where the baseline starts
    height: float  # font size after every matrix, in points
    render_mode: int
    fill_colour: Colour | None
    fill_alpha: float  # 0 paints nothing at all
    clip: Rect | None  # None means nothing was clipped away
    clip_exact: bool  # False once a non rectangular path narrowed the clip
    optional_content: tuple[str, ...]  # references of the groups in force
    declaration: Declaration | None  # what a span says this text really says
    font: str | None


@dataclass(frozen=True)
class FilledRectangle:
    """An axis aligned filled rectangle. Occlusion detection needs these; a
    non rectangular filled path is reported as its bounding box."""

    order: int
    site: Site
    rect: Rect
    colour: Colour | None
    alpha: float
    exact: bool


Event = TextRun | FilledRectangle
