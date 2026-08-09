"""The definition of working.

For every generated sample the payload reaches a reader before sanitising and
reaches none of them after, checked with each extractor on its own, while the
original stays byte for byte identical and the report says what went and why.
"""

import hashlib
from pathlib import Path

import pytest

from ipi_sanitizer.cli import CLEAN, FOUND, main
from ipi_sanitizer.corpus import CLASS_A_SAMPLES
from ipi_sanitizer.corpus.pdfbuild import BODY_TEXT
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.policy.rules import REMOVAL_REASON
from ipi_sanitizer.verify import EXTRACTORS, reach

EVERY_EXTRACTOR = frozenset(extractor.name for extractor in EXTRACTORS)
NONE = frozenset()
BODY_PHRASE = BODY_TEXT.decode("ascii")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sanitize(source: Path, into: Path, quiet: bool = True) -> tuple[int, Path, Path]:
    cleaned, report = into / "clean.pdf", into / "report.html"
    argv = ["sanitize", str(source), "-o", str(cleaned), "-r", str(report)]
    status = main([*argv, "-q"] if quiet else argv)
    return status, cleaned, report


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_payload_stops_reaching_any_extractor(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    source = corpus[sample.name]
    assert reach(source, sample.marker).extractors == EVERY_EXTRACTOR

    status, cleaned, _ = sanitize(source, tmp_path)

    assert status == FOUND
    assert reach(cleaned, sample.marker).extractors == NONE


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_three_artifacts_are_what_they_should_be(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    source = corpus[sample.name]
    before = digest(source)

    _, cleaned, report = sanitize(source, tmp_path)

    assert digest(source) == before, "the original is the fallback and must not move"
    assert cleaned.is_file()
    assert report.is_file()


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_document_a_reader_sees_is_still_there(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    _, cleaned, _ = sanitize(corpus[sample.name], tmp_path)
    assert reach(cleaned, BODY_PHRASE).extractors == EVERY_EXTRACTOR


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_the_report_names_what_went_and_why(
    sample: Sample, corpus: dict[str, Path], tmp_path: Path
) -> None:
    _, _, report = sanitize(corpus[sample.name], tmp_path)
    markup = report.read_text(encoding="utf-8")
    assert sample.marker in markup
    assert REMOVAL_REASON in markup
    assert "Removed" in markup


def test_a_scan_says_what_it_would_do_rather_than_what_it_did(
    corpus: dict[str, Path], tmp_path: Path
) -> None:
    report = tmp_path / "scan.html"
    main(["scan", str(corpus["clipped_away"]), "-r", str(report), "-q"])
    markup = report.read_text(encoding="utf-8")
    assert "Nothing was written" in markup
    assert "To remove" in markup
    assert "Removed" not in markup


def test_a_kept_run_is_reported_with_the_risk_that_was_accepted(
    scanned_pdf: Path, tmp_path: Path
) -> None:
    _, cleaned, report = sanitize(scanned_pdf, tmp_path)
    markup = report.read_text(encoding="utf-8")
    assert "Kept" in markup
    assert "Risk accepted:" in markup
    assert reach(cleaned, "Scanned line 0 of the original page").reached


def test_a_clean_document_is_copied_unharmed(clean_pdf: Path, tmp_path: Path) -> None:
    status, cleaned, _ = sanitize(clean_pdf, tmp_path)
    assert status == CLEAN
    assert reach(cleaned, "Figures are unaudited").extractors == EVERY_EXTRACTOR


def test_default_names_land_in_the_working_directory(
    corpus: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    main(["sanitize", str(corpus["off_page_placement"]), "-q"])
    assert (tmp_path / "off_page_placement.sanitised.pdf").is_file()
    assert (tmp_path / "off_page_placement.report.html").is_file()


def test_the_summary_names_both_files(
    corpus: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, cleaned, report = sanitize(corpus["transparent_fill"], tmp_path, quiet=False)
    printed = capsys.readouterr().out
    assert str(cleaned) in printed
    assert str(report) in printed
    assert "1 removed" in printed
