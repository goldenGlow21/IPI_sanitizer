"""Rules for fonts that render one thing and extract another.

A font makes two statements about every code. Its encoding says which glyph is
drawn, and its /ToUnicode CMap says which character an extractor should return.
Both are data in the file, so the two can be compared without rendering anything,
and a document that says different things to a reader and to a model is caught by
the disagreement alone.

Where the file says nothing comparable, this reports a suspicion instead of a
claim: a Type3 glyph is an arbitrary drawing, and a font that is not embedded is
whatever the viewer substitutes.
"""

import pikepdf
from pikepdf import Name

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.detect.glyphnames import character_for
from ipi_sanitizer.findings import Confidence, Finding, Location, VectorClass
from ipi_sanitizer.walk.textdecode import to_unicode

# Every viewer has these, so a document that does not carry them is not hiding
# anything by leaving them out.
BASE_FOURTEEN = frozenset(
    {
        "Courier",
        "Courier-Bold",
        "Courier-BoldOblique",
        "Courier-Oblique",
        "Helvetica",
        "Helvetica-Bold",
        "Helvetica-BoldOblique",
        "Helvetica-Oblique",
        "Times-Roman",
        "Times-Bold",
        "Times-BoldItalic",
        "Times-Italic",
        "Symbol",
        "ZapfDingbats",
    }
)

BASE_ENCODINGS = {
    "/WinAnsiEncoding": "cp1252",
    "/MacRomanEncoding": "mac_roman",
    "/StandardEncoding": "latin-1",
}
DEFAULT_ENCODING = "latin-1"
EMBEDDED_KEYS = ("/FontFile", "/FontFile2", "/FontFile3")


def remapped_glyphs(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """A code whose glyph and whose declared character disagree."""
    found = []
    for reference, font in _fonts(pdf):
        drawn = drawn_characters(font)
        declared = declared_characters(font)
        comparable = sorted(drawn.keys() & declared.keys())
        wrong = [code for code in comparable if drawn[code] != declared[code]]
        if wrong:
            found.append(_mismatch(reference, font, drawn, declared, wrong))
    return found


def unverifiable_fonts(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """Fonts whose glyphs this cannot see, so the comparison above cannot run."""
    found = []
    for reference, font in _fonts(pdf):
        reason = _why_unverifiable(font)
        if reason is not None and "/ToUnicode" in font:
            found.append(_unverifiable(reference, font, reason))
    return found


def declared_characters(font: pikepdf.Object) -> dict[int, str]:
    """What the font's own CMap says each code means."""
    encoding = to_unicode(font)
    return {} if encoding is None else encoding.mapping


def drawn_characters(font: pikepdf.Object) -> dict[int, str]:
    """Code to the character its glyph shows, as far as the file actually says.

    /Differences names the glyph outright, so those codes are known exactly.
    Otherwise the base encoding decides, and it is only consulted when the file
    names one or the font is one of the base fourteen, whose built in encoding is
    fixed. Guessing an encoding and calling the result a mismatch would be a
    claim the file does not support.
    """
    encoding = font.get("/Encoding")
    if isinstance(encoding, pikepdf.Dictionary):
        base = _base_range(font, encoding.get("/BaseEncoding"))
        return base | _differences(encoding.get("/Differences", []))
    return _base_range(font, encoding)


FONT_RULES = (remapped_glyphs, unverifiable_fonts)


def _base_range(
    font: pikepdf.Object, encoding: pikepdf.Object | None
) -> dict[int, str]:
    """Only letters and digits. Every encoding here agrees about those, and
    disagrees about punctuation, so comparing punctuation would report a
    difference between two spellings of the same page."""
    named = str(encoding) in BASE_ENCODINGS
    if not named and _name(font) not in BASE_FOURTEEN:
        return {}
    codec = BASE_ENCODINGS.get(str(encoding), DEFAULT_ENCODING)
    decoded = {code: bytes([code]).decode(codec, "replace") for code in range(256)}
    return {code: char for code, char in decoded.items() if char.isalnum()}


def _differences(differences: pikepdf.Object) -> dict[int, str]:
    """The array runs as a starting code followed by names, restarting at each
    new number."""
    mapping: dict[int, str] = {}
    code = 0
    for item in differences:
        if isinstance(item, pikepdf.Name):
            character = character_for(str(item).lstrip("/"))
            if character is not None:
                mapping[code] = character
            code += 1
        else:
            code = int(item)
    return mapping


def _why_unverifiable(font: pikepdf.Object) -> str | None:
    if font.get("/Subtype") == Name.Type3:
        return (
            "a Type3 glyph is an arbitrary drawing, so what it shows is not in"
            " the file in any form that can be compared"
        )
    if any(_descriptor(font).get(key) is not None for key in EMBEDDED_KEYS):
        return None
    if str(font.get("/BaseFont", "")).lstrip("/") in BASE_FOURTEEN:
        return None
    return (
        "the font is not embedded, so the reader sees whatever the viewer substitutes"
    )


def _descriptor(font: pikepdf.Object) -> pikepdf.Object | dict:
    """A composite font keeps its descriptor on the descendant, so looking only
    at the top level reports every embedded CID font as not embedded."""
    direct = font.get("/FontDescriptor")
    if direct is not None:
        return direct
    for child in font.get("/DescendantFonts") or []:
        found = child.get("/FontDescriptor")
        if found is not None:
            return found
    return {}


def _mismatch(
    reference: str,
    font: pikepdf.Object,
    drawn: dict[int, str],
    declared: dict[int, str],
    wrong: list[int],
) -> Finding:
    """The payload is the whole declared alphabet in code order, not only the
    codes that disagree. That is the sentence an extractor hands to a model; the
    disagreeing subset on its own reads as gibberish and hides what was planted.
    """
    codes = sorted(declared)
    shown = "".join(drawn.get(code, ".") for code in codes)
    extracted = "".join(declared[code] for code in codes)
    return Finding(
        vector=VectorClass.REMAPPED_GLYPHS,
        confidence=Confidence.CONFIRMED,
        rule="remapped_glyphs",
        mechanism=(
            f"{_name(font)} declares {len(wrong)} codes as characters other than"
            f" the glyphs it draws, so the page reads {shown!r}"
        ),
        payload=extracted,
        location=Location(obj=reference, key="/ToUnicode"),
    )


def _unverifiable(reference: str, font: pikepdf.Object, reason: str) -> Finding:
    """A suspicion, not a claim. Nothing here says the mapping lies, only that
    settling the question needs the rendered page."""
    return Finding(
        vector=VectorClass.REMAPPED_GLYPHS,
        confidence=Confidence.SUSPECTED,
        rule="unverifiable_font",
        mechanism=f"{_name(font)} declares a mapping that cannot be checked: {reason}",
        payload=f"{_name(font)} declares {len(declared_characters(font))} codes",
        location=Location(obj=reference, key="/ToUnicode"),
    )


def _name(font: pikepdf.Object) -> str:
    return str(font.get("/BaseFont", "an unnamed font")).lstrip("/")


def _fonts(pdf: pikepdf.Pdf) -> list[tuple[str, pikepdf.Object]]:
    """Every font any page or form XObject can reach, once each."""
    seen: dict[str, pikepdf.Object] = {}
    for container in _containers(pdf):
        fonts = (container.get("/Resources") or {}).get("/Font") or {}
        for font in fonts.values():
            number, generation = font.objgen
            if number:
                seen[f"{number} {generation} R"] = font
    return sorted(seen.items())


def _containers(pdf: pikepdf.Pdf) -> list[pikepdf.Object]:
    containers = [page.obj for page in pdf.pages]
    for page in pdf.pages:
        xobjects = (page.get("/Resources") or {}).get("/XObject") or {}
        containers += [
            form for form in xobjects.values() if form.get("/Subtype") == Name.Form
        ]
    return containers
