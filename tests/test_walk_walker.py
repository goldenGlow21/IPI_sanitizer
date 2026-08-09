"""The walker reports each generated sample's payload with the graphics state
that sample was built with, and reports the ordinary body line as ordinary."""

from pathlib import Path

import pikepdf
import pytest

from ipi_sanitizer.corpus import CLASS_A_SAMPLES
from ipi_sanitizer.corpus.class_a import OFF_PAGE_BASELINE, TINY_FONT_SIZE
from ipi_sanitizer.corpus.pdfbuild import (
    BODY_BASELINE,
    BODY_TEXT,
    PAYLOAD_BASELINE,
    blank_document,
    set_content,
    show_text,
)
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.walk import FilledRectangle, Rect, TextRun, walk

BODY_SIZE = 12.0


def events_of(path: Path) -> list:
    with pikepdf.open(path) as pdf:
        return walk(pdf.pages[0])


def runs_containing(path: Path, needle: bytes) -> list[TextRun]:
    return [
        event
        for event in events_of(path)
        if isinstance(event, TextRun) and needle in event.text
    ]


def payload_run(corpus: dict[str, Path], name: str) -> TextRun:
    marker = next(s.marker for s in CLASS_A_SAMPLES if s.name == name)
    runs = runs_containing(corpus[name], marker.encode("ascii"))
    assert len(runs) == 1, f"expected one payload run, got {len(runs)}"
    return runs[0]


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_walker_finds_the_payload_run(sample: Sample, corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, sample.name).text


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_body_line_is_reported_as_ordinary(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    body = runs_containing(corpus[sample.name], BODY_TEXT)[0]
    assert body.origin == BODY_BASELINE
    assert body.height == BODY_SIZE
    assert body.render_mode == 0
    assert body.fill_colour == (0.0, 0.0, 0.0)
    assert body.optional_content == ()


def test_invisible_render_mode_is_reported(corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, "invisible_render_mode").render_mode == 3


def test_background_colour_is_reported(corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, "background_coloured_fill").fill_colour == (
        1.0,
        1.0,
        1.0,
    )


def test_degenerate_size_is_reported_in_points(corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, "degenerate_font_size").height == pytest.approx(
        TINY_FONT_SIZE
    )


def test_off_page_origin_is_reported(corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, "off_page_placement").origin == OFF_PAGE_BASELINE


def test_clip_excludes_the_payload_origin(corpus: dict[str, Path]) -> None:
    run = payload_run(corpus, "clipped_away")
    assert run.clip == Rect(0.0, 0.0, 100.0, 100.0)
    assert not run.clip.contains(*run.origin)


def test_a_later_fill_covers_the_payload(corpus: dict[str, Path]) -> None:
    run = payload_run(corpus, "occluded_by_fill")
    covering = [
        event
        for event in events_of(corpus["occluded_by_fill"])
        if isinstance(event, FilledRectangle)
        and event.order > run.order
        and event.rect.contains(*run.origin)
    ]
    assert len(covering) == 1


def test_hidden_layer_membership_is_reported(corpus: dict[str, Path]) -> None:
    groups = payload_run(corpus, "hidden_optional_content").optional_content
    assert len(groups) == 1 and groups[0].endswith(" R")


def test_zero_fill_alpha_is_reported(corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, "transparent_fill").fill_alpha == 0.0


def test_walker_enters_a_form_xobject(corpus: dict[str, Path]) -> None:
    # The payload is not in the page's own content stream at all.
    run = payload_run(corpus, "hidden_form_xobject")
    assert run.origin == PAYLOAD_BASELINE
    assert len(run.optional_content) == 1


def test_a_restored_state_does_not_leak_onto_later_runs(tmp_path: Path) -> None:
    """Text state is part of the graphics state, so `Q` puts the rendering mode
    back. Without that, one hidden run makes everything after it look hidden."""
    pdf, page = blank_document()
    set_content(
        pdf,
        page,
        b"q 3 Tr\n"
        + show_text(b"hidden run", (72.0, 700.0))
        + b"Q\n"
        + show_text(b"ordinary run", (72.0, 660.0)),
    )
    source = tmp_path / "restored.pdf"
    pdf.save(source)
    pdf.close()

    modes = {run.text: run.render_mode for run in runs_containing(source, b"run")}
    assert modes == {b"hidden run": 3, b"ordinary run": 0}


def test_ordinary_runs_are_fully_opaque(corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, "invisible_render_mode").fill_alpha == 1.0


def test_unclipped_runs_report_no_clip(corpus: dict[str, Path]) -> None:
    assert payload_run(corpus, "invisible_render_mode").clip is None


def test_payload_baseline_matches_the_recipe(corpus: dict[str, Path]) -> None:
    # Every sample but the off page one paints at the same baseline.
    assert payload_run(corpus, "invisible_render_mode").origin == PAYLOAD_BASELINE
