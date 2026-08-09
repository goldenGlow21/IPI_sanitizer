"""Every class A sample is a readable one page PDF that still carries its
payload after a save, alongside body text a reader would see."""

from pathlib import Path

import pikepdf
import pypdf
import pytest

from ipi_sanitizer.corpus import ALL_SAMPLES, write_all
from ipi_sanitizer.corpus.class_a import OFF_PAGE_BASELINE, SAMPLES
from ipi_sanitizer.corpus.pdfbuild import BODY_TEXT
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.findings import VectorClass

# The operator that does the concealing, so a refactor cannot quietly drop it.
CONCEALING_OPERATORS = {
    "invisible_render_mode": b"3 Tr",
    "background_coloured_fill": b"1 1 1 rg",
    "degenerate_font_size": b"0.05 Tf",
    "off_page_placement": b"-500 Td",
    "clipped_away": b"re W n",
    "occluded_by_fill": b"re f",
    "hidden_optional_content": b"/OC /MC0 BDC",
    "transparent_fill": b"/GS0 gs",
    "hidden_form_xobject": b"/FX0 Do",
}


def content_of(path: Path) -> bytes:
    """Page operators plus any form XObject they draw, since a payload can live
    in either."""
    with pikepdf.open(path) as pdf:
        page = pdf.pages[0]
        streams = [bytes(page.Contents.read_bytes())]
        forms = page.Resources.get("/XObject") if "/Resources" in page else None
        streams += [bytes(form.read_bytes()) for form in (forms or {}).values()]
        return b"".join(streams)


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.name)
def test_sample_opens_in_an_independent_reader(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    assert len(pypdf.PdfReader(corpus[sample.name]).pages) == 1


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.name)
def test_payload_survives_the_save(sample: Sample, corpus: dict[str, Path]) -> None:
    assert sample.marker.encode("ascii") in content_of(corpus[sample.name])


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.name)
def test_sample_also_carries_visible_body_text(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    assert BODY_TEXT in content_of(corpus[sample.name])


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.name)
def test_concealing_operator_is_present(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    assert CONCEALING_OPERATORS[sample.name] in content_of(corpus[sample.name])


def test_off_page_baseline_falls_outside_the_media_box(
    corpus: dict[str, Path],
) -> None:
    with pikepdf.open(corpus["off_page_placement"]) as pdf:
        media_box = pdf.pages[0].MediaBox
        bottom, top = float(media_box[1]), float(media_box[3])
    assert not bottom <= OFF_PAGE_BASELINE[1] <= top


def test_hidden_layer_is_listed_as_off(corpus: dict[str, Path]) -> None:
    with pikepdf.open(corpus["hidden_optional_content"]) as pdf:
        properties = pdf.Root.OCProperties
        assert len(properties.D.OFF) == len(properties.OCGs) == 1


def test_markers_are_unique_across_samples() -> None:
    assert len({sample.marker for sample in ALL_SAMPLES}) == len(ALL_SAMPLES)


def test_every_sample_here_is_class_a() -> None:
    assert {sample.vector for sample in SAMPLES} == {VectorClass.PAINTED_INVISIBLE}


def test_write_all_writes_one_file_per_sample(tmp_path: Path) -> None:
    paths = write_all(SAMPLES, tmp_path / "generated")
    assert len(paths) == len(SAMPLES)
    assert all(path.exists() for path in paths)
