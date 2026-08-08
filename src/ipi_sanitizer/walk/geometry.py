"""Page geometry: the affine matrices PDF places everything with, and the
rectangles that bound and clip it.

A PDF matrix [a b c d e f] maps (x, y) to (a*x + c*y + e, b*x + d*y + f).
"""

from dataclasses import dataclass
from math import hypot


@dataclass(frozen=True)
class Matrix:
    a: float = 1.0
    b: float = 0.0
    c: float = 0.0
    d: float = 1.0
    e: float = 0.0
    f: float = 0.0

    def then(self, outer: "Matrix") -> "Matrix":
        """This transform first, then the outer one. PDF concatenates in this
        order, so `cm` gives new_ctm = operand.then(current_ctm)."""
        return Matrix(
            a=self.a * outer.a + self.b * outer.c,
            b=self.a * outer.b + self.b * outer.d,
            c=self.c * outer.a + self.d * outer.c,
            d=self.c * outer.b + self.d * outer.d,
            e=self.e * outer.a + self.f * outer.c + outer.e,
            f=self.e * outer.b + self.f * outer.d + outer.f,
        )

    def apply(self, x: float, y: float) -> tuple[float, float]:
        return (self.a * x + self.c * y + self.e, self.b * x + self.d * y + self.f)

    @property
    def vertical_scale(self) -> float:
        """How tall one unit of the source space is once it reaches the page.
        This is what turns a font size into a height a reader could measure."""
        return hypot(self.c, self.d)


IDENTITY = Matrix()


@dataclass(frozen=True)
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float

    @classmethod
    def around(cls, x0: float, y0: float, x1: float, y1: float) -> "Rect":
        """Corners in any order. PDF rectangles are not required to be ordered."""
        return cls(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))

    def contains(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

    def intersection(self, other: "Rect") -> "Rect | None":
        overlap = Rect(
            max(self.x0, other.x0),
            max(self.y0, other.y0),
            min(self.x1, other.x1),
            min(self.y1, other.y1),
        )
        if overlap.x0 > overlap.x1 or overlap.y0 > overlap.y1:
            return None
        return overlap

    def union(self, other: "Rect") -> "Rect":
        return Rect(
            min(self.x0, other.x0),
            min(self.y0, other.y0),
            max(self.x1, other.x1),
            max(self.y1, other.y1),
        )
