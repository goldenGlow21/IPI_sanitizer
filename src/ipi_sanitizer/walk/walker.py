"""Interprets a page's content stream and reports every text run with the
graphics state in force when it was painted.

Deliberate limits, each to be closed by the stage that needs it:
- glyph widths are not tracked, so a run's origin is where its showing operator
  began, not where the previous run left off
- form XObjects are not entered
- ExtGState is not read, so fully transparent text is not yet distinguishable
- a clip built from anything but rectangles is recorded as its bounding box and
  marked inexact
"""

from dataclasses import dataclass, replace
from functools import reduce

import pikepdf

from ipi_sanitizer.walk.events import Colour, Event, FilledRectangle, TextRun
from ipi_sanitizer.walk.geometry import IDENTITY, Matrix, Rect

BLACK: Colour = (0.0, 0.0, 0.0)
NOTHING = Rect(0.0, 0.0, -1.0, -1.0)  # an empty clip: contains() is always False

FILL_OPERATORS = frozenset({"f", "F", "f*", "B", "B*", "b", "b*"})
PAINT_OPERATORS = FILL_OPERATORS | {"S", "s", "n"}
CURVE_OPERATORS = frozenset({"m", "l", "c", "v", "y", "h"})


@dataclass
class _State:
    """The part of the graphics state that decides visibility."""

    ctm: Matrix = IDENTITY
    fill: Colour = BLACK
    clip: Rect | None = None  # None means nothing has been clipped away
    clip_exact: bool = True


def walk(page: pikepdf.Object) -> list[Event]:
    """Every text run and filled rectangle on one page, in painting order."""
    return _Walker().run(page)


def colour_from(values: list[float]) -> Colour:
    """One operand is grey, three are RGB, four are CMYK. Colour spaces set by
    /CS are not resolved, so a pattern or an indexed space is left as black."""
    match values:
        case [grey]:
            return (grey, grey, grey)
        case [red, green, blue]:
            return (red, green, blue)
        case [cyan, magenta, yellow, black]:
            return (
                (1.0 - min(1.0, cyan + black)),
                (1.0 - min(1.0, magenta + black)),
                (1.0 - min(1.0, yellow + black)),
            )
        case _:
            return BLACK


class _Walker:
    def __init__(self) -> None:
        self.state = _State()
        self.saved: list[_State] = []
        self.events: list[Event] = []
        self.order = 0
        self.text_matrix = IDENTITY
        self.line_matrix = IDENTITY
        self.font: str | None = None
        self.size = 0.0
        self.render_mode = 0
        self.rise = 0.0
        self.leading = 0.0
        self.path: list[Rect] = []
        self.path_exact = True
        self.pending_clip = False
        self.marked: list[str | None] = []

    def run(self, page: pikepdf.Object) -> list[Event]:
        for instruction in pikepdf.parse_content_stream(page):
            self._apply(str(instruction.operator), list(instruction.operands))
        return self.events

    def _apply(self, operator: str, operands: list[pikepdf.Object]) -> None:
        if operator == "q":
            self.saved.append(replace(self.state))
        elif operator == "Q" and self.saved:
            self.state = self.saved.pop()
        elif operator == "cm":
            self.state.ctm = Matrix(*_floats(operands)).then(self.state.ctm)
        elif operator in {"rg", "g", "k", "sc", "scn"}:
            self.state.fill = colour_from(_floats(operands))
        elif operator == "re":
            self.path.append(self._device_rect(*_floats(operands)))
        elif operator in CURVE_OPERATORS:
            self.path_exact = False
        elif operator in {"W", "W*"}:
            self.pending_clip = True
        elif operator in PAINT_OPERATORS:
            self._paint(operator)
        elif operator == "BT":
            self.text_matrix = self.line_matrix = IDENTITY
        elif operator == "Tf":
            self.font = str(operands[0])
            self.size = float(operands[1])
        elif operator == "Tm":
            self.text_matrix = self.line_matrix = Matrix(*_floats(operands))
        elif operator == "Td":
            self._next_line(*_floats(operands))
        elif operator == "TD":
            x, y = _floats(operands)
            self.leading = -y
            self._next_line(x, y)
        elif operator == "TL":
            self.leading = float(operands[0])
        elif operator == "T*":
            self._next_line(0.0, -self.leading)
        elif operator == "Tr":
            self.render_mode = int(float(operands[0]))
        elif operator == "Ts":
            self.rise = float(operands[0])
        elif operator == "Tj":
            self._show(bytes(operands[0]))
        elif operator == "TJ":
            self._show(_joined(operands[0]))
        elif operator == "'":
            self._next_line(0.0, -self.leading)
            self._show(bytes(operands[0]))
        elif operator == '"':
            self._next_line(0.0, -self.leading)
            self._show(bytes(operands[2]))
        elif operator in {"BDC", "BMC"}:
            self.marked.append(_optional_content_name(operator, operands))
        elif operator == "EMC" and self.marked:
            self.marked.pop()

    def _next_line(self, x: float, y: float) -> None:
        self.line_matrix = Matrix(e=x, f=y).then(self.line_matrix)
        self.text_matrix = self.line_matrix

    def _device_rect(self, x: float, y: float, width: float, height: float) -> Rect:
        corners = [
            self.state.ctm.apply(x, y),
            self.state.ctm.apply(x + width, y),
            self.state.ctm.apply(x, y + height),
            self.state.ctm.apply(x + width, y + height),
        ]
        xs = [point[0] for point in corners]
        ys = [point[1] for point in corners]
        return Rect(min(xs), min(ys), max(xs), max(ys))

    def _paint(self, operator: str) -> None:
        if operator in FILL_OPERATORS:
            for rect in self.path:
                self._record(FilledRectangle(0, rect, self.state.fill, self.path_exact))
        if self.pending_clip:
            self._clip()
        self.path = []
        self.path_exact = True
        self.pending_clip = False

    def _clip(self) -> None:
        if not self.path:
            self.state.clip_exact = False  # a clip we cannot describe
            return
        region = reduce(Rect.union, self.path)
        if self.state.clip is None:
            self.state.clip = region
        else:
            self.state.clip = self.state.clip.intersection(region) or NOTHING
        self.state.clip_exact = self.state.clip_exact and self.path_exact

    def _show(self, text: bytes) -> None:
        if not text:
            return
        rendered = self.text_matrix.then(self.state.ctm)
        self._record(
            TextRun(
                order=0,
                text=text,
                origin=rendered.apply(0.0, self.rise),
                height=self.size * rendered.vertical_scale,
                render_mode=self.render_mode,
                fill_colour=self.state.fill,
                clip=self.state.clip,
                optional_content=tuple(name for name in self.marked if name),
                font=self.font,
            )
        )

    def _record(self, event: Event) -> None:
        self.order += 1
        self.events.append(replace(event, order=self.order))


def _floats(operands: list[pikepdf.Object]) -> list[float]:
    return [float(operand) for operand in operands]


def _joined(array: pikepdf.Object) -> bytes:
    """A TJ array interleaves strings with kerning numbers. Only the strings
    carry text, and the numbers move the cursor by fractions of an em."""
    return b"".join(bytes(item) for item in array if isinstance(item, pikepdf.String))


def _optional_content_name(operator: str, operands: list[pikepdf.Object]) -> str | None:
    """Only /OC marked content can hide a run. Any other marked content still
    has to be tracked, so that its EMC pops the right entry."""
    if operator == "BDC" and len(operands) == 2 and str(operands[0]) == "/OC":
        return str(operands[1]).lstrip("/")
    return None
