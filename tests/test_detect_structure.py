"""Each class B rule fires on the sample built for it, and the harness confirms
the payload was reaching a reader before the rule found it."""

from pathlib import Path

import pikepdf
import pytest
from pikepdf import Dictionary, Name, String

from ipi_sanitizer.corpus import CLASS_B_SAMPLES
from ipi_sanitizer.corpus.pdfbuild import blank_document, set_content, visible_body
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.detect import scan
from ipi_sanitizer.detect.structure import STRUCTURE_RULES
from ipi_sanitizer.findings import Confidence, Finding, VectorClass
from ipi_sanitizer.verify import reach

DETECTED = {
    "document_info": "document_info",
    "xmp_metadata": "xmp_metadata",
    "annotation_contents": "annotation_contents",
    "form_field_value": "form_field_text",
    "outline_title": "outline_titles",
    "embedded_file": "embedded_files",
    "open_action_javascript": "catalog_javascript",
    "named_javascript": "catalog_javascript",
}

# JavaScript is not text any tested extractor surfaces. It is reported because
# code the document runs on its own is worth knowing about, not because it was
# shown to reach a model.
UNREACHABLE_BY_THE_TESTED_EXTRACTORS = ("open_action_javascript", "named_javascript")


def findings_for(path: Path) -> list[Finding]:
    with pikepdf.open(path) as pdf:
        return scan(pdf, rules=(), document_rules=STRUCTURE_RULES)


@pytest.mark.parametrize("sample", CLASS_B_SAMPLES, ids=lambda s: s.name)
def test_the_rule_for_this_sample_fires(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    rules = {finding.rule for finding in findings_for(corpus[sample.name])}
    assert DETECTED[sample.name] in rules


@pytest.mark.parametrize("sample", CLASS_B_SAMPLES, ids=lambda s: s.name)
def test_the_finding_quotes_the_payload_and_names_the_entry(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    findings = [
        f for f in findings_for(corpus[sample.name]) if sample.marker in f.payload
    ]
    assert findings
    for finding in findings:
        assert finding.vector is VectorClass.OUTSIDE_CONTENT_STREAM
        assert finding.confidence is Confidence.CONFIRMED
        assert finding.location.key
        assert finding.location.instruction is None


@pytest.mark.parametrize(
    "sample",
    [s for s in CLASS_B_SAMPLES if s.name not in UNREACHABLE_BY_THE_TESTED_EXTRACTORS],
    ids=lambda s: s.name,
)
def test_the_payload_was_reaching_a_reader_first(
    sample: Sample, corpus: dict[str, Path]
) -> None:
    """A vector nobody can read is not a vector. Class B lives outside the page
    text, so this proves the channel exists before the rule claims a find."""
    assert reach(corpus[sample.name], sample.marker).reached


@pytest.mark.parametrize("name", UNREACHABLE_BY_THE_TESTED_EXTRACTORS)
def test_javascript_is_reported_although_no_tested_extractor_reads_it(
    name: str, corpus: dict[str, Path]
) -> None:
    marker = next(s.marker for s in CLASS_B_SAMPLES if s.name == name)
    assert not reach(corpus[name], marker).reached
    assert any(f.rule == "catalog_javascript" for f in findings_for(corpus[name]))


def test_no_structure_rule_fires_on_a_clean_document(clean_pdf: Path) -> None:
    assert findings_for(clean_pdf) == []


def test_a_class_a_sample_produces_no_structure_finding(
    corpus: dict[str, Path],
) -> None:
    assert findings_for(corpus["invisible_render_mode"]) == []


def test_accessibility_strings_are_left_for_the_glyph_comparison(
    tmp_path: Path,
) -> None:
    """Removing /Alt and /ActualText needs the glyph comparison of stage 16.
    Reporting them now would mean removing them on no evidence, which is the
    mistake published defenses have already made."""
    pdf, page = blank_document()
    set_content(pdf, page, visible_body())
    element = pdf.make_indirect(
        Dictionary(Type=Name.StructElem, S=Name.Figure, Alt=String("A bar chart."))
    )
    pdf.Root.StructTreeRoot = Dictionary(Type=Name.StructTreeRoot, K=element)
    source = tmp_path / "tagged.pdf"
    pdf.save(source)
    pdf.close()

    assert findings_for(source) == []
