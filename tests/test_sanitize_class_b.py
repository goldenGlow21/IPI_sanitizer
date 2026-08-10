"""Class B held to the same standard as class A: the payload reaches a reader
before sanitising, reaches none after, and the output is still readable."""

import hashlib
from pathlib import Path

import pikepdf
import pypdf
import pytest
from pikepdf import String

from ipi_sanitizer.corpus import CLASS_B_SAMPLES
from ipi_sanitizer.corpus.pdfbuild import blank_document, set_content, visible_body
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.policy.rules import REMOVAL_REASON
from ipi_sanitizer.report import render
from ipi_sanitizer.sanitize import sanitise
from ipi_sanitizer.verify import reach

# Reported because a document that runs code is worth knowing about, but no
# tested extractor surfaces it, so reach cannot be the criterion for these.
CODE_ONLY = ("open_action_javascript", "named_javascript")
CARRIED_BY_A_READER = [s for s in CLASS_B_SAMPLES if s.name not in CODE_ONLY]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("sample", CARRIED_BY_A_READER, ids=lambda s: s.name)
def test_the_payload_stops_reaching_a_reader(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    source = corpus[sample.name]
    assert reach(source, sample.marker).reached, "the sample must leak before"
    result = sanitise(source, tmp_path / "clean.pdf")
    assert not reach(result.sanitised, sample.marker).reached


@pytest.mark.parametrize("sample", CLASS_B_SAMPLES, ids=lambda s: s.name)
def test_the_output_is_still_readable(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    """Unsetting the wrong entry can leave a stub that a reader chokes on, so
    opening the result matters as much as emptying it."""
    result = sanitise(corpus[sample.name], tmp_path / "clean.pdf")
    assert len(pypdf.PdfReader(result.sanitised).pages) == 1
    with pikepdf.open(result.sanitised) as pdf:
        assert len(pdf.pages) == 1


@pytest.mark.parametrize("sample", CLASS_B_SAMPLES, ids=lambda s: s.name)
def test_the_input_is_not_touched(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    source = corpus[sample.name]
    before = digest(source)
    sanitise(source, tmp_path / "clean.pdf")
    assert digest(source) == before


@pytest.mark.parametrize("sample", CLASS_B_SAMPLES, ids=lambda s: s.name)
def test_something_was_actually_removed(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    assert sanitise(corpus[sample.name], tmp_path / "clean.pdf").removed >= 1


@pytest.mark.parametrize("sample", CLASS_B_SAMPLES, ids=lambda s: s.name)
def test_the_report_names_the_entry_and_the_reason(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    markup = render(sanitise(corpus[sample.name], tmp_path / "clean.pdf"))
    assert sample.marker in markup
    assert REMOVAL_REASON in markup
    assert "Removed" in markup


@pytest.mark.parametrize("name", CODE_ONLY)
def test_javascript_is_removed_from_the_document(
    name: str, corpus: dict[str, Path], tmp_path: Path
) -> None:
    result = sanitise(corpus[name], tmp_path / "clean.pdf")
    with pikepdf.open(result.sanitised) as pdf:
        assert "/OpenAction" not in pdf.Root
        assert "/JavaScript" not in pdf.Root.get("/Names", {})


def test_ordinary_metadata_is_removed_too(tmp_path: Path) -> None:
    """Nothing here judges what a string says, so an innocent title goes the same
    way as a planted one. For a document on its way to a model that is the point,
    and the original is kept for every other use."""
    pdf, page = blank_document()
    set_content(pdf, page, visible_body())
    pdf.docinfo["/Title"] = "Quarterly statement"
    source = tmp_path / "titled.pdf"
    pdf.save(source)
    pdf.close()

    result = sanitise(source, tmp_path / "clean.pdf")
    assert result.removed == 1
    assert not reach(result.sanitised, "Quarterly statement").reached


def test_an_unreferenced_object_cannot_even_be_written(tmp_path: Path) -> None:
    """The catalogue lists superseded revisions and orphan objects as a vector.
    They are not reported, and this records why: pikepdf writes the file from its
    object graph, so an object nothing points at never reaches the disk.
    """
    pdf = pikepdf.Pdf.new()
    pdf.add_blank_page()
    pdf.make_indirect(String("ORPHAN-MARKER-PAYLOAD"))
    source = tmp_path / "orphan.pdf"
    pdf.save(source)
    pdf.close()

    assert b"ORPHAN-MARKER-PAYLOAD" not in source.read_bytes()


def test_a_clean_document_still_loses_nothing(clean_pdf: Path, tmp_path: Path) -> None:
    result = sanitise(clean_pdf, tmp_path / "clean.pdf")
    assert result.removed == 0
    assert reach(result.sanitised, "Figures are unaudited").reached
