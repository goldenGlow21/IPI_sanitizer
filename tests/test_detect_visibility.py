"""Each visibility rule fires on the sample built for it, stays silent on every
other sample, and stays silent on an ordinary document."""

from pathlib import Path

import pikepdf
import pytest

from ipi_sanitizer.corpus import CLASS_A_SAMPLES
from ipi_sanitizer.detect import scan
from ipi_sanitizer.detect.visibility import VISIBILITY_RULES, luminance
from ipi_sanitizer.findings import Confidence, Finding, VectorClass

# The one mechanism each sample should draw out of the visibility rules.
DETECTED = {
    "invisible_render_mode": "text rendering mode 3",
    "background_coloured_fill": "fill colour matches the background",
    "degenerate_font_size": "font size below legibility",
    "transparent_fill": "fill alpha of zero",
}

# Concealed by geometry or by layers, which these rules do not look at.
NOT_YET_DETECTED = (
    "off_page_placement",
    "clipped_away",
    "occluded_by_fill",
    "hidden_optional_content",
    "hidden_form_xobject",
)


def findings_for(path: Path) -> list[Finding]:
    """Only the visibility rules, so this file cannot pass on another rule's work."""
    with pikepdf.open(path) as pdf:
        return scan(pdf, VISIBILITY_RULES)


def marker_of(name: str) -> str:
    return next(sample.marker for sample in CLASS_A_SAMPLES if sample.name == name)


@pytest.mark.parametrize(("name", "mechanism"), sorted(DETECTED.items()))
def test_rule_fires_on_its_own_sample(
    name: str, mechanism: str, corpus: dict[str, Path]
) -> None:
    findings = findings_for(corpus[name])
    assert [finding.mechanism for finding in findings] == [mechanism]


@pytest.mark.parametrize("name", sorted(DETECTED))
def test_finding_is_confirmed_and_quotes_the_payload(
    name: str, corpus: dict[str, Path]
) -> None:
    finding = findings_for(corpus[name])[0]
    assert finding.confidence is Confidence.CONFIRMED
    assert marker_of(name) in finding.payload
    assert finding.vector is VectorClass.PAINTED_INVISIBLE


@pytest.mark.parametrize("name", sorted(DETECTED))
def test_finding_locates_the_run_on_its_page(
    name: str, corpus: dict[str, Path]
) -> None:
    location = findings_for(corpus[name])[0].location
    assert location.page == 1
    assert location.instruction is not None
    assert location.obj.endswith(" R")


@pytest.mark.parametrize("name", NOT_YET_DETECTED)
def test_rules_stay_silent_on_other_concealments(
    name: str, corpus: dict[str, Path]
) -> None:
    assert findings_for(corpus[name]) == []


def test_no_rule_fires_on_a_clean_document(clean_pdf: Path) -> None:
    assert findings_for(clean_pdf) == []


def test_small_print_alone_is_not_a_finding(clean_pdf: Path) -> None:
    # The control carries an 8pt footnote under an 18pt heading.
    assert not any(
        "font size" in finding.mechanism for finding in findings_for(clean_pdf)
    )


def test_a_scanned_page_is_reported_as_an_ocr_layer(scanned_pdf: Path) -> None:
    findings = findings_for(scanned_pdf)
    assert findings, "the invisible layer is still concealed text and is reported"
    assert {f.rule for f in findings} == {"ocr_text_layer"}
    assert {f.confidence for f in findings} == {Confidence.SUSPECTED}


def test_a_single_invisible_run_is_not_mistaken_for_a_scan(
    corpus: dict[str, Path],
) -> None:
    finding = findings_for(corpus["invisible_render_mode"])[0]
    assert finding.rule == "invisible_render_mode"
    assert finding.confidence is Confidence.CONFIRMED


def test_luminance_separates_black_from_white() -> None:
    assert luminance((0.0, 0.0, 0.0)) == 0.0
    assert luminance((1.0, 1.0, 1.0)) == pytest.approx(1.0)


def test_luminance_weights_green_above_blue() -> None:
    assert luminance((0.0, 1.0, 0.0)) > luminance((0.0, 0.0, 1.0))
