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
class TextRun:
    """One text showing operator with the state that decides whether a reader
    could have seen it."""

    order: int
    site: Site
    text: bytes  # the codes the operator shows
    characters: str  # what those codes mean, which is what an extractor returns
    origin: tuple[float, float]  # device space, where the baseline starts
    height: float  # font size after every matrix, in points
    render_mode: int
    fill_colour: Colour
    fill_alpha: float  # 0 paints nothing at all
    clip: Rect | None  # None means nothing was clipped away
    clip_exact: bool  # False once a non rectangular path narrowed the clip
    optional_content: tuple[str, ...]  # references of the groups in force
    font: str | None


@dataclass(frozen=True)
class FilledRectangle:
    """An axis aligned filled rectangle. Occlusion detection needs these; a
    non rectangular filled path is reported as its bounding box."""

    order: int
    site: Site
    rect: Rect
    colour: Colour
    alpha: float
    exact: bool


Event = TextRun | FilledRectangle
