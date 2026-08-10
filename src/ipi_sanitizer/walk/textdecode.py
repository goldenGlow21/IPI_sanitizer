"""Turns the bytes a text operator shows into the characters an extractor
returns.

The mapping is data in the file. A /ToUnicode CMap, when the font has one, says
what each code means, and that is what pypdf and pdfplumber follow. Without one
the code is treated as a single byte in Latin-1, which is what the base fonts
assume. A payload made of characters that occupy no space is invisible until
this decoding happens.
"""

import re

import pikepdf

# The CMap operators that carry the mapping. Anything else in the stream, such
# as the code space range, does not change what a code means.
_BFCHAR = re.compile(rb"beginbfchar(.*?)endbfchar", re.DOTALL)
_BFRANGE = re.compile(rb"beginbfrange(.*?)endbfrange", re.DOTALL)
_PAIR = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_TRIPLE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")

CodeMap = dict[int, str]


def to_unicode(font: pikepdf.Object | None) -> CodeMap | None:
    """The font's declared code to character mapping, or None when it has none
    and the caller should fall back to Latin-1."""
    if font is None or "/ToUnicode" not in font:
        return None
    return parse_cmap(bytes(font.ToUnicode.read_bytes()))


def parse_cmap(data: bytes) -> CodeMap:
    mapping: CodeMap = {}
    for block in _BFRANGE.findall(data):
        for low, high, start in _TRIPLE.findall(block):
            first, last, target = int(low, 16), int(high, 16), int(start, 16)
            for offset in range(last - first + 1):
                mapping[first + offset] = _characters(target + offset)
    for block in _BFCHAR.findall(data):
        for code, target in _PAIR.findall(block):
            mapping[int(code, 16)] = _characters(int(target, 16), len(target))
    return mapping


def decode(text: bytes, mapping: CodeMap | None) -> str:
    """One byte per code. Multi byte codes need the font's code space range,
    which no sample here uses and which is not read."""
    if mapping is None:
        return text.decode("latin-1")
    return "".join(mapping.get(code, chr(code)) for code in text)


def _characters(value: int, digits: int = 4) -> str:
    """A CMap target of more than four hex digits is a UTF-16BE sequence, which
    is how a single code stands for a surrogate pair or several characters."""
    if digits <= 4:
        return chr(value)
    width = (digits + 3) // 4 * 2
    return value.to_bytes(width, "big").decode("utf-16-be", "replace")
