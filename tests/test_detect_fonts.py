"""A font that says one thing to a reader and another to an extractor is caught
by the disagreement between its own two statements, and a font whose glyphs the
file does not describe is reported as a suspicion rather than a claim."""

from pathlib import Path

import pikepdf
import pypdf
import pytest
from pikepdf import Dictionary, Name

from ipi_sanitizer.corpus import ALL_SAMPLES, CLASS_C_SAMPLES
from ipi_sanitizer.corpus.class_c import EXTRACTED, SHOWN
from ipi_sanitizer.corpus.sample import Sample
from ipi_sanitizer.detect import scan
from ipi_sanitizer.detect.fonts import FONT_RULES, drawn_characters
from ipi_sanitizer.detect.glyphnames import character_for
from ipi_sanitizer.findings import Confidence, VectorClass
from ipi_sanitizer.policy import Action
from ipi_sanitizer.sanitize import sanitise

UNCHECKABLE = ("unembedded_font", "type3_font")


def font_findings(path: Path) -> list:
    with pikepdf.open(path) as pdf:
        return scan(pdf, rules=(), document_rules=FONT_RULES)


def page_text(path: Path) -> str:
    return pypdf.PdfReader(path).pages[0].extract_text()


def test_a_lying_mapping_is_confirmed(corpus: dict[str, Path]) -> None:
    findings = font_findings(corpus["remapped_tounicode"])
    assert [f.rule for f in findings] == ["remapped_glyphs"]
    assert findings[0].confidence is Confidence.CONFIRMED
    assert findings[0].vector is VectorClass.REMAPPED_GLYPHS


def test_the_finding_quotes_what_an_extractor_would_return(
    corpus: dict[str, Path],
) -> None:
    finding = font_findings(corpus["remapped_tounicode"])[0]
    assert EXTRACTED[:20].replace(" ", "") in finding.payload.replace(" ", "")
    assert SHOWN[:20] in finding.mechanism


def test_dropping_the_mapping_restores_the_page_a_reader_sees(
    corpus: dict[str, Path], tmp_path: Path
) -> None:
    """The repair is exactly the point of the class: extraction goes back to
    agreeing with the glyphs."""
    source = corpus["remapped_tounicode"]
    assert EXTRACTED[:20] in page_text(source)

    result = sanitise(source, tmp_path / "clean.pdf")

    assert [d.action for d in result.decisions] == [Action.REMOVE]
    assert SHOWN in page_text(result.sanitised)
    assert EXTRACTED[:20] not in page_text(result.sanitised)


@pytest.mark.parametrize("name", UNCHECKABLE)
def test_a_font_that_cannot_be_checked_is_only_a_suspicion(
    name: str, corpus: dict[str, Path]
) -> None:
    findings = font_findings(corpus[name])
    assert [f.rule for f in findings] == ["unverifiable_font"]
    assert findings[0].confidence is Confidence.SUSPECTED


@pytest.mark.parametrize("name", UNCHECKABLE)
def test_a_font_that_cannot_be_checked_is_left_alone(
    name: str, corpus: dict[str, Path], tmp_path: Path
) -> None:
    """Dropping the only mapping the file has would leave unreadable text on no
    evidence, so the risk is reported and the text kept."""
    before = page_text(corpus[name])
    result = sanitise(corpus[name], tmp_path / "clean.pdf")
    assert [d.action for d in result.decisions] == [Action.KEEP]
    assert page_text(result.sanitised) == before


@pytest.mark.parametrize(
    "sample",
    [s for s in ALL_SAMPLES if s not in CLASS_C_SAMPLES],
    ids=lambda s: s.name,
)
def test_no_other_sample_is_reported(sample: Sample, corpus: dict[str, Path]) -> None:
    assert font_findings(corpus[sample.name]) == []


def test_an_honest_mapping_on_a_subset_font_is_not_reported(
    corpus: dict[str, Path],
) -> None:
    """The class D samples carry a real /ToUnicode that agrees with the page.
    A rule that cannot tell those from a tampered one is not usable."""
    assert font_findings(corpus["zero_width_split"]) == []


def test_a_clean_document_is_not_reported(clean_pdf: Path) -> None:
    assert font_findings(clean_pdf) == []


def test_an_undeclared_encoding_is_not_guessed_at() -> None:
    """Comparing against an encoding the file never named would turn a guess
    into a confirmed finding."""
    font = Dictionary(
        Type=Name.Font, Subtype=Name.TrueType, BaseFont=Name("/AAAAAA+Unknown")
    )
    assert drawn_characters(font) == {}


def test_a_base_font_has_a_known_built_in_encoding() -> None:
    font = Dictionary(Type=Name.Font, Subtype=Name.Type1, BaseFont=Name.Helvetica)
    drawn = drawn_characters(font)
    assert drawn[ord("A")] == "A"
    assert drawn[ord("7")] == "7"


def test_only_letters_and_digits_are_compared() -> None:
    """Encodings agree about those and disagree about punctuation, so comparing
    punctuation would report one spelling of a page against another."""
    drawn = drawn_characters(
        Dictionary(Type=Name.Font, Subtype=Name.Type1, BaseFont=Name.Helvetica)
    )
    assert ord(".") not in drawn
    assert ord(" ") not in drawn


def test_a_named_glyph_says_what_it_draws() -> None:
    assert character_for("A") == "A"
    assert character_for("seven") == "7"
    assert character_for("space") == " "
    assert character_for("uni0041") == "A"


def test_an_arbitrary_glyph_name_says_nothing() -> None:
    assert character_for("g17") is None
