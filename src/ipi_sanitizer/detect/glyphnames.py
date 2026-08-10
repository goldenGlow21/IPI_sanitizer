"""What a glyph name says the glyph looks like.

A font maps a code to a glyph name and the name to a shape. The name is the only
statement about the shape that a file makes without being rendered, so it is what
a declared mapping can be checked against. Adobe's glyph list gives the standard
names; only the printable Latin range is needed here, because a name outside it
cannot be compared and is left alone.
"""

import re
from string import ascii_letters

_UNI = re.compile(r"^uni([0-9A-Fa-f]{4})$")
_U = re.compile(r"^u([0-9A-Fa-f]{4,6})$")

DIGITS = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
)

PUNCTUATION = {
    "space": " ",
    "exclam": "!",
    "quotedbl": '"',
    "numbersign": "#",
    "dollar": "$",
    "percent": "%",
    "ampersand": "&",
    "quotesingle": "'",
    "parenleft": "(",
    "parenright": ")",
    "asterisk": "*",
    "plus": "+",
    "comma": ",",
    "hyphen": "-",
    "period": ".",
    "slash": "/",
    "colon": ":",
    "semicolon": ";",
    "less": "<",
    "equal": "=",
    "greater": ">",
    "question": "?",
    "at": "@",
    "bracketleft": "[",
    "backslash": "\\",
    "bracketright": "]",
    "underscore": "_",
    "braceleft": "{",
    "bar": "|",
    "braceright": "}",
}

# A letter's standard name is the letter itself, which is why the table below is
# only the parts that are not.
STANDARD: dict[str, str] = (
    {letter: letter for letter in ascii_letters}
    | {name: str(value) for value, name in enumerate(DIGITS)}
    | PUNCTUATION
)


def character_for(name: str) -> str | None:
    """The character a glyph name stands for, or None when the name says nothing
    this can check. A subset font is free to call its glyphs g1 and g2."""
    if name in STANDARD:
        return STANDARD[name]
    for pattern in (_UNI, _U):
        match = pattern.match(name)
        if match:
            return chr(int(match.group(1), 16))
    return None
