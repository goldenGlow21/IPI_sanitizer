"""The writer takes the marked text out, leaves the input untouched, and hands
back a file other readers can still open."""

import hashlib
from pathlib import Path

import pikepdf
import pypdf
import pytest
from pikepdf import ContentStreamInstruction, Operator

from ipi_sanitizer.corpus import CLASS_A_SAMPLES
from ipi_sanitizer.corpus.pdfbuild import BODY_TEXT
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.policy import Action
from ipi_sanitizer.sanitize import sanitise
from ipi_sanitizer.sanitize.rewrite import replacement
from ipi_sanitizer.verify import reach

BODY_PHRASE = BODY_TEXT.decode("ascii")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def operation(operands: list, name: str) -> ContentStreamInstruction:
    return ContentStreamInstruction(operands, Operator(name))


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_input_is_not_touched(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    source = corpus[sample.name]
    before = digest(source)
    sanitise(source, tmp_path / "out.pdf")
    assert digest(source) == before


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_output_opens_in_both_extractors(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    result = sanitise(corpus[sample.name], tmp_path / "out.pdf")
    assert len(pypdf.PdfReader(result.sanitised).pages) == 1
    with pikepdf.open(result.sanitised) as pdf:
        assert len(pdf.pages) == 1


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_payload_no_longer_reaches_a_reader(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    source = corpus[sample.name]
    assert reach(source, sample.marker).reached, "the sample must leak before"
    result = sanitise(source, tmp_path / "out.pdf")
    assert not reach(result.sanitised, sample.marker).reached


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_visible_document_survives(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    result = sanitise(corpus[sample.name], tmp_path / "out.pdf")
    assert reach(result.sanitised, BODY_PHRASE).reached


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_exactly_the_marked_runs_are_removed(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    result = sanitise(corpus[sample.name], tmp_path / "out.pdf")
    marked = [d for d in result.decisions if d.action is Action.REMOVE]
    assert result.removed == len(marked) == 1


def test_a_clean_document_keeps_all_its_text(clean_pdf: Path, tmp_path: Path) -> None:
    result = sanitise(clean_pdf, tmp_path / "clean.pdf")
    assert result.removed == 0
    assert reach(result.sanitised, "Figures are unaudited").reached


def test_a_scanned_page_keeps_its_ocr_layer(scanned_pdf: Path, tmp_path: Path) -> None:
    """The exception the policy grants has to survive the writer, or a scanned
    document comes out with no text at all."""
    result = sanitise(scanned_pdf, tmp_path / "scan.pdf")
    assert result.findings
    assert result.removed == 0
    assert reach(result.sanitised, "Scanned line 0 of the original page").reached


def test_writing_over_the_input_is_refused(
    corpus: dict[str, Path], tmp_path: Path
) -> None:
    source = tmp_path / "same.pdf"
    source.write_bytes(corpus["clipped_away"].read_bytes())
    with pytest.raises(ValueError, match="somewhere else"):
        sanitise(source, source)


def test_a_removed_tj_leaves_nothing_behind() -> None:
    assert replacement(operation([pikepdf.String("hidden")], "Tj")) == []


def test_a_removed_quote_still_moves_to_the_next_line() -> None:
    """The quote operators position as well as draw, so dropping them outright
    would shift every line that follows."""
    kept = replacement(operation([pikepdf.String("hidden")], "'"))
    assert [str(item.operator) for item in kept] == ["T*"]


def test_a_removed_double_quote_keeps_its_spacing_and_the_line_break() -> None:
    kept = replacement(operation([3, 1, pikepdf.String("hidden")], '"'))
    assert [str(item.operator) for item in kept] == ["Tw", "Tc", "T*"]
    assert [float(item.operands[0]) for item in kept[:2]] == [3.0, 1.0]
