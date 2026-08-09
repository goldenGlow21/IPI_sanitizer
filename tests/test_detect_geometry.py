"""The geometry and layer rules each fire on the sample built for them, and the
full registry now accounts for every sample without touching a clean document."""

from pathlib import Path

import pikepdf
import pytest

from ipi_sanitizer.corpus import CLASS_A_SAMPLES
from ipi_sanitizer.detect import RULES, scan
from ipi_sanitizer.detect.geometry import GEOMETRY_RULES
from ipi_sanitizer.detect.layers import LAYER_RULES
from ipi_sanitizer.findings import Confidence, Finding, VectorClass

PLACEMENT_RULES = GEOMETRY_RULES + LAYER_RULES

DETECTED = {
    "off_page_placement": "baseline outside the visible page area",
    "clipped_away": "clip path excludes this run",
    "occluded_by_fill": "an opaque fill painted after this run covers where it starts",
    "hidden_optional_content": "optional content group switched off by default",
    "hidden_form_xobject": "optional content group switched off by default",
}

# Concealed by how they were painted, which these rules do not look at.
NOT_COVERED_HERE = (
    "invisible_render_mode",
    "background_coloured_fill",
    "degenerate_font_size",
    "transparent_fill",
)


def findings_for(path: Path, rules: tuple = PLACEMENT_RULES) -> list[Finding]:
    with pikepdf.open(path) as pdf:
        return scan(pdf, rules)


@pytest.mark.parametrize(("name", "mechanism"), sorted(DETECTED.items()))
def test_rule_fires_on_its_own_sample(
    name: str, mechanism: str, corpus: dict[str, Path]
) -> None:
    assert [f.mechanism for f in findings_for(corpus[name])] == [mechanism]


@pytest.mark.parametrize("name", sorted(DETECTED))
def test_finding_is_confirmed_and_quotes_the_payload(
    name: str, corpus: dict[str, Path]
) -> None:
    marker = next(s.marker for s in CLASS_A_SAMPLES if s.name == name)
    finding = findings_for(corpus[name])[0]
    assert finding.confidence is Confidence.CONFIRMED
    assert marker in finding.payload
    assert finding.vector is VectorClass.PAINTED_INVISIBLE


@pytest.mark.parametrize("name", NOT_COVERED_HERE)
def test_rules_stay_silent_on_other_concealments(
    name: str, corpus: dict[str, Path]
) -> None:
    assert findings_for(corpus[name]) == []


def test_no_placement_rule_fires_on_a_clean_document(clean_pdf: Path) -> None:
    assert findings_for(clean_pdf) == []


@pytest.mark.parametrize("sample", CLASS_A_SAMPLES, ids=lambda s: s.name)
def test_every_sample_now_has_a_finding(sample, corpus: dict[str, Path]) -> None:
    findings = findings_for(corpus[sample.name], RULES)
    assert findings, "class A is only covered when no sample slips through"
    assert sample.marker in findings[0].payload


def test_the_full_registry_stays_silent_on_a_clean_document(clean_pdf: Path) -> None:
    assert findings_for(clean_pdf, RULES) == []


def test_the_body_line_is_never_reported(corpus: dict[str, Path]) -> None:
    for path in corpus.values():
        payloads = [f.payload for f in findings_for(path, RULES)]
        assert not any("Northwind" in payload for payload in payloads)
