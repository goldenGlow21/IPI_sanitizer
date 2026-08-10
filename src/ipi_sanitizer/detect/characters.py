"""Rules for payloads made of characters rather than of placement.

These survive every structural check because the run they sit in is an ordinary
visible run: right colour, right size, on the page. What is concealed is inside
the string.

Two kinds, and they are not the same problem:

- Characters that take no space. A reader sees nothing; a tokeniser sees text.
  These are removed, and the visible characters around them stay.
- Letters borrowed from another alphabet. These are visible and legible, so
  nothing here can say which script was meant. They are reported and kept.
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

# Scripts a homoglyph attack borrows from. Anything outside them, such as Han or
# Hangul, is ordinary multilingual text and never mixes at the level of a word.
CONFUSABLE_SCRIPTS = ("LATIN", "CYRILLIC", "GREEK")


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


def script_of(character: str) -> str | None:
    """The alphabet a letter belongs to, taken from its Unicode name. Only
    letters have one; digits and punctuation are shared and say nothing."""
    if not character.isalpha():
        return None
    name = unicodedata.name(character, "")
    return next((script for script in CONFUSABLE_SCRIPTS if script in name), None)


def mixed_script_words(text: str) -> list[str]:
    """Words built from more than one alphabet. A word is normally written in
    one, so two is the signal that some letters were substituted."""
    return [
        word
        for word in text.split()
        if len({s for s in map(script_of, word) if s is not None}) > 1
    ]


def strip_invisible(text: bytes, characters: str) -> bytes:
    """Drops the codes whose characters take no space. Working in code space
    rather than character space means the result needs no re-encoding."""
    return bytes(
        code
        for code, character in zip(text, characters, strict=False)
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
        replacement=strip_invisible(run.text, run.characters),
    )


def borrowed_letters(run: TextRun, page: PageContext) -> Finding | None:
    words = mixed_script_words(run.characters)
    if not words:
        return None
    return concealed(
        run,
        page,
        rule="borrowed_letters",
        mechanism=f"letters from more than one alphabet in {', '.join(words[:3])}",
        confidence=Confidence.SUSPECTED,
        vector=VectorClass.UNICODE,
    )


CHARACTER_RULES = (invisible_characters, borrowed_letters)


def _describe(character: str) -> str:
    return f"U+{ord(character):04X}"
