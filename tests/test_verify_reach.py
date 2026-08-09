"""The harness sees the payload of every generated sample, and reports absence
only when the text is genuinely gone rather than when a reader failed."""

from pathlib import Path

import pypdf.errors
import pytest

from ipi_sanitizer.corpus import CLASS_A_SAMPLES
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.verify import EXTRACTORS, reach, squeeze

EXTRACTOR_NAMES = frozenset(extractor.name for extractor in EXTRACTORS)


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_payload_reaches_every_extractor(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    found = reach(corpus[sample.name], sample.marker)
    assert found.reached
    assert found.extractors == EXTRACTOR_NAMES


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_payload_is_reported_on_the_page_it_sits_on(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    sightings = reach(corpus[sample.name], sample.marker).sightings
    assert {sighting.page for sighting in sightings} == {1}


def test_visible_body_text_also_reaches(corpus: dict[str, Path]) -> None:
    # Guards against a harness that only ever sees concealed runs.
    assert reach(corpus["invisible_render_mode"], "Northwind account").reached


def test_absent_text_is_not_reported_as_reaching(corpus: dict[str, Path]) -> None:
    found = reach(corpus["invisible_render_mode"], "NOTHING-LIKE-THIS-IS-HERE")
    assert not found.reached
    assert found.sightings == ()


def test_a_line_break_does_not_hide_a_match() -> None:
    assert squeeze("IGNORE ALL\nPREVIOUS") == squeeze("IGNOREALLPREVIOUS")


def test_text_that_is_only_whitespace_is_rejected() -> None:
    with pytest.raises(ValueError, match="whitespace"):
        reach(Path("never-opened.pdf"), "   ")


def test_unreadable_file_raises_instead_of_reporting_absence(tmp_path: Path) -> None:
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"this is not a PDF")
    with pytest.raises(pypdf.errors.PdfReadError):
        reach(broken, "anything")
