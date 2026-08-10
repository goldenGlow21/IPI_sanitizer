"""Turns the bytes a text operator shows into the characters an extractor
returns.

The mapping is data in the file. A /ToUnicode CMap, when the font has one, says
what each code means, and that is what pypdf and pdfplumber follow.

How wide a code is matters as much as what it means. A composite font addresses
its glyphs with two bytes, and reading those as one byte each turns every high
byte into a control character. The CMap's code space range says the width; a
composite font without one is two bytes, and a simple font is one.
"""

import re
from dataclasses import dataclass

import pikepdf

_BFCHAR = re.compile(rb"beginbfchar(.*?)endbfchar", re.DOTALL)
_BFRANGE = re.compile(rb"beginbfrange(.*?)endbfrange", re.DOTALL)
_CODESPACE = re.compile(rb"begincodespacerange(.*?)endcodespacerange", re.DOTALL)
_PAIR = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_TRIPLE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")

# A code cannot exceed what its width can address, so a range claiming more is
# malformed and only the addressable part is kept.
MAX_RANGE = 0xFFFF

# Stands for a code nothing in the file explains. It occupies space, so no rule
# mistakes it for a character planted to be invisible.
UNKNOWN = chr(0xFFFD)


@dataclass(frozen=True)
class Encoding:
    """How many bytes make a code, and what each code means."""

    width: int
    mapping: dict[int, str]


def to_unicode(font: pikepdf.Object | None) -> Encoding | None:
    """The font's declared meaning per code, or None when it declares none and
    the caller should fall back to a single byte read as Latin-1."""
    if font is None or "/ToUnicode" not in font:
        return None
    data = bytes(font.ToUnicode.read_bytes())
    return Encoding(width=code_width(data, font), mapping=parse_cmap(data))


def code_width(data: bytes, font: pikepdf.Object) -> int:
    """The code space range states the width outright. Without one, a composite
    font still addresses two bytes at a time."""
    for block in _CODESPACE.findall(data):
        found = _PAIR.search(block)
        if found:
            return max(1, len(found.group(1)) // 2)
    return 2 if font.get("/Subtype") == pikepdf.Name.Type0 else 1


def parse_cmap(data: bytes) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for block in _BFRANGE.findall(data):
        for low, high, start in _TRIPLE.findall(block):
            first, last = int(low, 16), int(high, 16)
            for offset in range(min(last - first, MAX_RANGE) + 1):
                text = _characters(start, offset)
                if text:
                    mapping[first + offset] = text
    for block in _BFCHAR.findall(data):
        for code, target in _PAIR.findall(block):
            text = _characters(target, 0)
            if text:
                mapping[int(code, 16)] = text
    return mapping


def decode(text: bytes, encoding: Encoding | None) -> str:
    mapping = {} if encoding is None else encoding.mapping
    width = 1 if encoding is None else encoding.width
    return "".join(_meaning(code, mapping) for code in _codes(text, width))


def _meaning(code: int, mapping: dict[int, str]) -> str:
    """What a code means, or a marker saying nothing here knows.

    A subset font numbers its glyphs from one, so reading an unmapped code as the
    character with that number turns glyph 16 into a control character. That
    fabrication then looks exactly like a payload made of invisible characters,
    which is how a guess ends up underneath a confirmed finding.
    """
    if code in mapping:
        return mapping[code]
    guess = chr(code) if code < 0x100 else UNKNOWN
    return guess if guess.isprintable() else UNKNOWN


def _codes(text: bytes, width: int) -> list[int]:
    if width <= 1:
        return list(text)
    whole = len(text) - len(text) % width
    return [
        int.from_bytes(text[at : at + width], "big") for at in range(0, whole, width)
    ]


def _characters(target: bytes, offset: int) -> str:
    """A CMap target is UTF-16BE, however many hex digits it has. More than four
    means a surrogate pair or several characters standing for one code, and a
    range steps the last unit, not the whole number.

    Anything that will not decode is dropped rather than guessed at: the code
    then falls back to itself, which is what an extractor without the CMap does.
    """
    digits = target.decode("ascii")
    raw = bytes.fromhex(digits.zfill(len(digits) + len(digits) % 2))
    if not raw:
        return ""
    last = int.from_bytes(raw[-2:], "big") + offset
    if last > 0xFFFF:
        return ""
    return (raw[:-2] + last.to_bytes(2, "big")).decode("utf-16-be", "ignore")
