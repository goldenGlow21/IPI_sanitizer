"""Rules for payloads made of characters rather than of placement.

These survive every structural check because the run they sit in is an ordinary
visible run: right colour, right size, on the page. What is concealed is inside
the string.

Only one kind is reported: characters that take no space. A reader sees nothing;
a tokeniser sees text. These are removed and the visible characters around them
stay.

Letters borrowed from another alphabet were reported here and no longer are. On
sixteen real papers the rule found 164 pieces of ordinary mathematics, such as a
Greek variable beside a Latin one, and no payload. Nothing in a document says
which alphabet its author meant, and the substitution defeats keyword filters,
which this project does not use.
"""

import unicodedata

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.detect.rule import concealed
from ipi_sanitizer.findings import Confidence, Finding, VectorClass
from ipi_sanitizer.walk import TextRun

ZERO_WIDTH = frozenset("\u200b\u200c\u200d\u2060\ufeff")
# Reorder displayed text away from the order the characters are stored in.
BIDI_CONTROLS = frozenset(
    "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"
)
SOFT_HYPHEN = "\u00ad"
TAG_RANGE = range(0xE0000, 0xE0080)  # invisible to a renderer, text to a tokeniser
KEPT_CONTROLS = frozenset("\t\n\r")


def occupies_no_space(character: str) -> bool:
    if character in KEPT_CONTROLS:
        return False
    return (
        character in ZERO_WIDTH
        or character in BIDI_CONTROLS
        or character == SOFT_HYPHEN
        or ord(character) in TAG_RANGE
        or unicodedata.category(character) in {"Cc", "Cf"}
    )


def strip_invisible(text: bytes, characters: str, width: int = 1) -> bytes:
    """Drops the codes whose characters take no space.

    Working in code space rather than character space means the result needs no
    re-encoding. A composite font addresses two bytes at a time, so the codes are
    taken a width at a time and not a byte at a time.
    """
    codes = [
        text[at : at + width] for at in range(0, len(text) - len(text) % width, width)
    ]
    return b"".join(
        code
        for code, character in zip(codes, characters, strict=False)
        if not occupies_no_space(character)
    )


def invisible_characters(run: TextRun, page: PageContext) -> Finding | None:
    found = [c for c in run.characters if occupies_no_space(c)]
    if not found:
        return None
    return concealed(
        run,
        page,
        rule="invisible_characters",
        mechanism=f"{len(found)} characters that occupy no space, "
        + ", ".join(sorted({_describe(c) for c in found})),
        confidence=Confidence.CONFIRMED,
        vector=VectorClass.UNICODE,
        replacement=strip_invisible(run.text, run.characters, run.code_width),
    )


CHARACTER_RULES = (invisible_characters,)


def _describe(character: str) -> str:
    return f"U+{ord(character):04X}"
