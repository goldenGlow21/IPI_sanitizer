"""Rules for text that is never in a content stream.

Everything here is concealed by construction: no page paints it, and document
loaders hand it to a model anyway. There is no threshold to tune, so these rules
report what they find and the policy decides what happens to it.

Accessibility strings, /Alt and /ActualText, are deliberately absent. Removing
them needs the glyph comparison that arrives at roadmap stage 16, and until then
the policy keeps them.
"""

import pikepdf
from pikepdf import Name

from ipi_sanitizer.detect.alternates import canonical
from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.detect.rule import outside_the_stream
from ipi_sanitizer.findings import Finding

ANNOTATION_TEXT = "/Contents"
FIELD_KEYS = ("/V", "/DV", "/TU")


def document_info(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """The oldest metadata a PDF has. Every loader reads it, no page shows it."""
    if "/Info" not in pdf.trailer:
        return []
    info = pdf.trailer.Info
    return [
        outside_the_stream(
            rule="document_info",
            mechanism=f"document information dictionary {key}",
            payload=str(info[key]),
            obj=_reference(info),
            key=key,
        )
        for key in info.keys()
        if _text(info[key])
    ]


def xmp_metadata(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """A second copy of the metadata, in XML, which can disagree with the first."""
    if "/Metadata" not in pdf.Root:
        return []
    return [
        outside_the_stream(
            rule="xmp_metadata",
            mechanism="XMP metadata stream",
            payload=bytes(pdf.Root.Metadata.read_bytes()).decode("utf-8", "replace"),
            # The catalog holds the reference, so that is what has to be unset.
            obj=_reference(pdf.Root),
            key="/Metadata",
        )
    ]


def annotation_contents(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """A note's text. A viewer shows it only if the reader opens the note."""
    return [
        outside_the_stream(
            rule="annotation_contents",
            mechanism=f"{_subtype(annotation)} annotation contents",
            payload=str(annotation[ANNOTATION_TEXT]),
            obj=_reference(annotation),
            key=ANNOTATION_TEXT,
            page=number,
        )
        for number, annotation in _annotations(pdf)
        if ANNOTATION_TEXT in annotation and _text(annotation[ANNOTATION_TEXT])
    ]


def form_field_text(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """A field's value, default value and tooltip. None of them is on the page
    unless the field is drawn, and a loader reads them either way."""
    if "/AcroForm" not in pdf.Root:
        return []
    return [
        outside_the_stream(
            rule="form_field_text",
            mechanism=f"form field {key}",
            payload=str(field[key]),
            obj=_reference(field),
            key=key,
        )
        for field in pdf.Root.AcroForm.get("/Fields", [])
        for key in FIELD_KEYS
        if key in field and _text(field[key])
    ]


def outline_titles(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """Bookmark titles live in the navigation pane, not on any page.

    A title that repeats a heading the page already shows is navigation, not
    concealed content, and reporting those buries the report: sixteen real papers
    produced 356 of them and no payload. Only a title that appears nowhere in the
    document is text a reader has no way of seeing.
    """
    shown = canonical(
        "".join(run.characters for page in pages for run in page.text_runs)
    )
    return [
        outside_the_stream(
            rule="outline_titles",
            mechanism="outline entry title that appears on no page",
            payload=str(entry.Title),
            obj=_reference(entry),
            key="/Title",
        )
        for entry in _outline_entries(pdf)
        if "/Title" in entry
        and _text(entry.Title)
        and canonical(str(entry.Title)) not in shown
    ]


def embedded_files(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """An attachment is a whole second document that some loaders walk into."""
    return [
        outside_the_stream(
            rule="embedded_files",
            mechanism=f"embedded file {name}",
            payload=f"{name}: {content}",
            # The whole name tree branch goes. Unsetting only the file itself
            # leaves a specification pointing at nothing, which pypdf rejects.
            obj=_reference(pdf.Root),
            key="/Names/EmbeddedFiles",
        )
        for name, content in _attachments(pdf)
    ]


def catalog_javascript(pdf: pikepdf.Pdf, pages: list[PageContext]) -> list[Finding]:
    """Code the document runs on its own. It is not text a page shows, and the
    tested extractors do not surface it, but its presence is worth reporting."""
    return [
        outside_the_stream(
            rule="catalog_javascript",
            mechanism=f"JavaScript at {where}",
            payload=str(action.JS),
            obj=_reference(pdf.Root),
            key=key,
        )
        for where, key, action in _javascript_actions(pdf)
    ]


STRUCTURE_RULES = (
    document_info,
    xmp_metadata,
    annotation_contents,
    form_field_text,
    outline_titles,
    embedded_files,
    catalog_javascript,
)


def _annotations(pdf: pikepdf.Pdf) -> list[tuple[int, pikepdf.Object]]:
    return [
        (number, annotation)
        for number, page in enumerate(pdf.pages, 1)
        for annotation in page.get("/Annots", [])
    ]


def _outline_entries(pdf: pikepdf.Pdf) -> list[pikepdf.Object]:
    """Walks the sibling chain from the first entry. Nested children are reached
    through /First on each entry."""
    root = pdf.Root.get("/Outlines")
    entries: list[pikepdf.Object] = []
    pending = [root.First] if root is not None and "/First" in root else []
    while pending:
        entry = pending.pop()
        entries.append(entry)
        if "/First" in entry:
            pending.append(entry.First)
        if "/Next" in entry:
            pending.append(entry.Next)
    return entries


def _attachments(pdf: pikepdf.Pdf) -> list[tuple[str, str]]:
    found = []
    for name, spec in _name_tree(pdf, "/EmbeddedFiles"):
        stream = spec.get("/EF", {}).get("/F")
        if stream is not None:
            found.append((name, bytes(stream.read_bytes()).decode("utf-8", "replace")))
    return found


def _javascript_actions(pdf: pikepdf.Pdf) -> list[tuple[str, str, pikepdf.Object]]:
    found = []
    action = pdf.Root.get("/OpenAction")
    if action is not None and action.get("/S") == Name.JavaScript:
        found.append(("/OpenAction", "/OpenAction", action))
    found += [
        ("the name tree", "/Names/JavaScript", entry)
        for _name, entry in _name_tree(pdf, "/JavaScript")
        if entry.get("/S") == Name.JavaScript
    ]
    return found


def _name_tree(pdf: pikepdf.Pdf, branch: str) -> list[tuple[str, pikepdf.Object]]:
    """A name tree stores its entries as a flat array of alternating name and
    value. Nested /Kids are not followed; no generator writes them here."""
    names = pdf.Root.get("/Names")
    tree = None if names is None else names.get(branch)
    flat = [] if tree is None else list(tree.get("/Names", []))
    return [
        (str(name), value) for name, value in zip(flat[::2], flat[1::2], strict=False)
    ]


def _subtype(annotation: pikepdf.Object) -> str:
    return str(annotation.get("/Subtype", "/Annot")).lstrip("/").lower()


def _text(value: pikepdf.Object) -> bool:
    return bool(str(value).strip())


def _reference(obj: pikepdf.Object) -> str:
    number, generation = obj.objgen
    return f"{number} {generation} R"
