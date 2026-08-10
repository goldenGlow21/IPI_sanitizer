"""Interprets a page's content stream and reports every text run with the
graphics state in force when it was painted.

Deliberate limits, each to be closed by the stage that needs it:
- glyph widths are not tracked, so a run's origin is where its showing operator
  began, not where the previous run left off
- a clip built from anything but rectangles is recorded as its bounding box and
  the run is marked inexact
"""

from dataclasses import dataclass, replace
from decimal import Decimal

import pikepdf
from pikepdf import Dictionary

from ipi_sanitizer.walk.events import (
    Colour,
    Declaration,
    Event,
    FilledRectangle,
    Site,
    TextRun,
)
from ipi_sanitizer.walk.geometry import IDENTITY, Matrix, Rect
from ipi_sanitizer.walk.textdecode import Encoding, decode, to_unicode

BLACK: Colour = (0.0, 0.0, 0.0)
NOTHING = Rect(0.0, 0.0, -1.0, -1.0)  # an empty clip: contains() is always False
MAX_FORM_DEPTH = 8  # a form XObject may reference another; this stops a cycle
NUMBER_TYPES = (int, float, Decimal)

DEVICE_COLOUR_OPERATORS = frozenset({"rg", "g", "k"})
FILL_OPERATORS = frozenset({"f", "F", "f*", "B", "B*", "b", "b*"})
PAINT_OPERATORS = FILL_OPERATORS | {"S", "s", "n"}
CURVE_OPERATORS = frozenset({"m", "l", "c", "v", "y", "h"})


@dataclass
class _State:
    """The part of the graphics state that decides visibility.

    Text state belongs here, not beside it: the specification makes font, size,
    rendering mode, rise and leading part of the graphics state, so `q` saves
    them and `Q` restores them. Keeping them outside would leak a `3 Tr` set
    inside one q/Q block onto every run after it.
    """

    ctm: Matrix = IDENTITY
    fill: Colour | None = BLACK  # None once a colour space this cannot read is chosen
    fill_alpha: float = 1.0
    clip: Rect | None = None  # None means nothing has been clipped away
    clip_exact: bool = True
    font: str | None = None
    codes: Encoding | None = None  # the active font's code width and meaning
    size: float = 0.0
    render_mode: int = 0
    rise: float = 0.0
    leading: float = 0.0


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
                1.0 - min(1.0, cyan + black),
                1.0 - min(1.0, magenta + black),
                1.0 - min(1.0, yellow + black),
            )
        case _:
            return BLACK


class _Walker:
    def __init__(self) -> None:
        self.state = _State()
        self.saved: list[_State] = []
        self.events: list[Event] = []
        self.order = 0
        # The text and line matrices are reset by BT and are not part of the
        # graphics state, so q and Q leave them alone.
        self.text_matrix = IDENTITY
        self.line_matrix = IDENTITY
        self.path: list[Rect] = []
        self.path_exact = True
        self.pending_clip = False
        self.marked: list[tuple[str | None, Declaration | None]] = []
        self.spans = 0
        self.site = Site("", 0)

    def run(self, page: pikepdf.Object) -> list[Event]:
        self._stream(page, _resources(page), depth=0)
        return self.events

    def _stream(
        self, container: pikepdf.Object, resources: Dictionary, depth: int
    ) -> None:
        held = self.site
        reference = _reference(container) or ""
        for index, instruction in enumerate(pikepdf.parse_content_stream(container)):
            self.site = Site(reference, index)
            self._apply(
                str(instruction.operator), list(instruction.operands), resources, depth
            )
        self.site = held

    def _apply(
        self,
        operator: str,
        operands: list[pikepdf.Object],
        resources: Dictionary,
        depth: int,
    ) -> None:
        if operator == "q":
            self.saved.append(replace(self.state))
        elif operator == "Q" and self.saved:
            self.state = self.saved.pop()
        elif operator == "cm":
            self.state.ctm = Matrix(*_floats(operands)).then(self.state.ctm)
        elif operator == "gs":
            self._graphics_state(resources, str(operands[0]))
        elif operator in {"rg", "g", "k", "sc", "scn"}:
            self._fill_colour(operator, operands)
        elif operator == "re":
            self.path.append(self._device_rect(*_floats(operands)))
        elif operator in CURVE_OPERATORS:
            self.path_exact = False
        elif operator in {"W", "W*"}:
            self.pending_clip = True
        elif operator in PAINT_OPERATORS:
            self._paint(operator)
        elif operator == "Do":
            self._form(resources, str(operands[0]), depth)
        elif operator == "BT":
            self.text_matrix = self.line_matrix = IDENTITY
        elif operator == "Tf":
            self.state.font = str(operands[0])
            self.state.codes = to_unicode(_lookup(resources, "/Font", str(operands[0])))
            self.state.size = float(operands[1])
        elif operator == "Tm":
            self.text_matrix = self.line_matrix = Matrix(*_floats(operands))
        elif operator == "Td":
            self._next_line(*_floats(operands))
        elif operator == "TD":
            x, y = _floats(operands)
            self.state.leading = -y
            self._next_line(x, y)
        elif operator == "TL":
            self.state.leading = float(operands[0])
        elif operator == "T*":
            self._next_line(0.0, -self.state.leading)
        elif operator == "Tr":
            self.state.render_mode = int(float(operands[0]))
        elif operator == "Ts":
            self.state.rise = float(operands[0])
        elif operator == "Tj":
            self._show(bytes(operands[0]))
        elif operator == "TJ":
            self._show(_joined(operands[0]))
        elif operator == "'":
            self._next_line(0.0, -self.state.leading)
            self._show(bytes(operands[0]))
        elif operator == '"':
            self._next_line(0.0, -self.state.leading)
            self._show(bytes(operands[2]))
        elif operator in {"BDC", "BMC"}:
            self._begin_marked(operator, operands, resources)
        elif operator == "EMC" and self.marked:
            self.marked.pop()

    def _fill_colour(self, operator: str, operands: list[pikepdf.Object]) -> None:
        """Only `rg`, `g` and `k` say outright what colour they mean.

        `sc` and `scn` mean whatever the colour space chosen by `cs` says, which
        is not tracked here, and `scn` may name a pattern, which is a drawing of
        its own. Reading three operands as red, green and blue would be a guess,
        and a guess must not end up underneath a confirmed finding, so the colour
        becomes unknown instead and no rule may compare against it.
        """
        values = _numbers(operands)
        self.state.fill = (
            colour_from(values)
            if operator in DEVICE_COLOUR_OPERATORS and values is not None
            else None
        )

    def _begin_marked(
        self, operator: str, operands: list[pikepdf.Object], resources: Dictionary
    ) -> None:
        """Every marked content start has to be recorded, whether or not it says
        anything, so that its EMC pops the right entry."""
        properties = _properties(operator, operands, resources)
        self.marked.append(
            (_group(properties), self._declaration(properties, operands))
        )

    def _declaration(
        self, properties: pikepdf.Object | None, operands: list[pikepdf.Object]
    ) -> Declaration | None:
        if properties is None:
            return None
        for key in ("/ActualText", "/Alt"):
            if key in properties:
                self.spans += 1
                return Declaration(
                    span=self.spans,
                    key=key,
                    text=str(properties[key]),
                    site=self.site,
                    obj=_reference(operands[1]) if len(operands) > 1 else None,
                )
        return None

    def _graphics_state(self, resources: Dictionary, key: str) -> None:
        """Only the fill alpha matters here: /ca 0 paints glyphs that are
        perfectly transparent whatever colour the page behind them is."""
        parameters = _lookup(resources, "/ExtGState", key)
        if parameters is not None and "/ca" in parameters:
            self.state.fill_alpha = float(parameters["/ca"])

    def _form(self, resources: Dictionary, key: str, depth: int) -> None:
        """A form XObject is a content stream of its own, with its own matrix,
        resources, and optionally its own visibility."""
        form = _lookup(resources, "/XObject", key)
        if form is None or depth >= MAX_FORM_DEPTH:
            return
        if str(form.get("/Subtype", "")) != "/Form":
            return

        # A form's stream can carry more Q than q, and popping past the boundary
        # would restore the outer page from the wrong entry. The stack is cut
        # back to where it was instead of trusting the form to balance it.
        held, depth_before = replace(self.state), len(self.saved)
        marks = len(self.marked)
        if "/Matrix" in form:
            self.state.ctm = Matrix(*_floats(list(form.Matrix))).then(self.state.ctm)
        self.marked.append((_reference(form.get("/OC")), None))

        self._stream(form, _resources(form) or resources, depth + 1)

        del self.saved[depth_before:]
        del self.marked[marks:]
        self.state = held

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
                self._record(
                    FilledRectangle(
                        order=0,
                        site=self.site,
                        rect=rect,
                        colour=self.state.fill,
                        alpha=self.state.fill_alpha,
                        exact=self.path_exact,
                    )
                )
        if self.pending_clip:
            self._clip()
        self.path = []
        self.path_exact = True
        self.pending_clip = False

    def _clip(self) -> None:
        if not self.path:
            self.state.clip_exact = False  # a clip we cannot describe
            return
        region = self.path[0]
        for rect in self.path[1:]:
            region = region.union(rect)
        if self.state.clip is None:
            self.state.clip = region
        else:
            self.state.clip = self.state.clip.intersection(region) or NOTHING
        self.state.clip_exact = self.state.clip_exact and self.path_exact

    def _show(self, text: bytes) -> None:
        """A run that decodes to nothing is not reported. A composite font shown
        an odd number of bytes has a trailing partial code, which addresses no
        glyph and hands a model no text."""
        characters = decode(text, self.state.codes)
        if not text or not characters:
            return
        rendered = self.text_matrix.then(self.state.ctm)
        self._record(
            TextRun(
                order=0,
                site=self.site,
                text=text,
                characters=characters,
                code_width=self.state.codes.width if self.state.codes else 1,
                origin=rendered.apply(0.0, self.state.rise),
                height=self.state.size * rendered.vertical_scale,
                render_mode=self.state.render_mode,
                fill_colour=self.state.fill,
                fill_alpha=self.state.fill_alpha,
                clip=self.state.clip,
                clip_exact=self.state.clip_exact,
                optional_content=tuple(group for group, _ in self.marked if group),
                declaration=next(
                    (found for _, found in reversed(self.marked) if found), None
                ),
                font=self.state.font,
            )
        )

    def _record(self, event: Event) -> None:
        self.order += 1
        self.events.append(replace(event, order=self.order))


def _floats(operands: list[pikepdf.Object]) -> list[float]:
    return [float(operand) for operand in operands]


def _numbers(operands: list[pikepdf.Object]) -> list[float] | None:
    """None when any operand is not a number, which the colour operators allow."""
    if all(_numeric(operand) for operand in operands):
        return _floats(operands)
    return None


def _numeric(operand: pikepdf.Object) -> bool:
    """A number arrives as a plain int or a Decimal. Anything else, a name or a
    string, comes back as a pikepdf object, and asking one of those about an
    attribute raises rather than answering."""
    return isinstance(operand, NUMBER_TYPES) and not isinstance(operand, bool)


def _resources(container: pikepdf.Object) -> Dictionary:
    return container.Resources if "/Resources" in container else Dictionary()


def _lookup(resources: Dictionary, category: str, key: str) -> pikepdf.Object | None:
    entries = resources.get(category)
    return None if entries is None else entries.get(key)


def _reference(obj: pikepdf.Object | None) -> str | None:
    """An indirect object's identity: how a rule matches a run against the groups
    the document switches off, and how a rewriter finds the stream again.

    A page arrives wrapped, so the underlying dictionary is what carries objgen.
    Direct objects have no identity.
    """
    if obj is None:
        return None
    number, generation = getattr(obj, "obj", obj).objgen
    return f"{number} {generation} R" if number else None


def _joined(array: pikepdf.Object) -> bytes:
    """A TJ array interleaves strings with kerning numbers. Only the strings
    carry text, and the numbers move the cursor by fractions of an em."""
    return b"".join(bytes(item) for item in array if isinstance(item, pikepdf.String))


def _properties(
    operator: str, operands: list[pikepdf.Object], resources: Dictionary
) -> pikepdf.Object | None:
    """The dictionary a BDC carries, either written out in the operand or named
    in the /Properties resource."""
    if operator != "BDC" or len(operands) != 2:
        return None
    target = operands[1]
    if isinstance(target, pikepdf.Name):
        return _lookup(resources, "/Properties", str(target))
    return target


def _group(properties: pikepdf.Object | None) -> str | None:
    """An optional content group entered by marked content. A group is named by
    the whole property object, which is the reference a rule matches on."""
    if properties is None or properties.get("/Type") != pikepdf.Name.OCG:
        return None
    return _reference(properties)
