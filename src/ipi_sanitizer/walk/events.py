"""What the walker reports, in the order the page paints it.

Order matters because PDF has no z index: a fill that appears after a text run
covers it. Every class A rule is a predicate over these.
"""

from dataclasses import dataclass

from ipi_sanitizer.walk.geometry import Rect

Colour = tuple[float, float, float]


@dataclass(frozen=True)
class TextRun:
    """One text showing operator with the state that decides whether a reader
    could have seen it."""

    order: int
    text: bytes
    origin: tuple[float, float]  # device space, where the baseline starts
    height: float  # font size after every matrix, in points
    render_mode: int
    fill_colour: Colour
    clip: Rect | None  # None means nothing was clipped away
    optional_content: tuple[str, ...]  # marked content groups in force
    font: str | None


@dataclass(frozen=True)
class FilledRectangle:
    """An axis aligned filled rectangle. Occlusion detection needs these; a
    non rectangular filled path is reported as its bounding box."""

    order: int
    rect: Rect
    colour: Colour
    exact: bool


Event = TextRun | FilledRectangle
