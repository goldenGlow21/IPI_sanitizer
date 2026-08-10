"""The evaluation reports what was measured and says what the measurement is
worth, including when there was nothing real to measure against."""

from pathlib import Path

import pytest

from ipi_sanitizer.cli import main
from ipi_sanitizer.corpus import ALL_SAMPLES
from ipi_sanitizer.evalreport import GENERATED_CAVEAT, NO_REAL_SAMPLES, REAL_CAVEAT
from ipi_sanitizer.evalreport import render as render_evaluation
from ipi_sanitizer.evaluate import evaluate


@pytest.fixture(scope="module")
def measured():
    return evaluate(None)


def test_every_sample_is_measured(measured) -> None:
    assert len(measured.generated) == len(ALL_SAMPLES)


def test_every_sample_is_found(measured) -> None:
    missed = [r.sample.name for r in measured.generated if not r.detected]
    assert missed == []


def test_everything_acted_on_stays_fixed(measured) -> None:
    """Sanitising the output again must report none of the rules that were
    acted on. A rule the policy kept is expected to fire again."""
    unfixed = [r.sample.name for r in measured.generated if not r.fixed]
    assert unfixed == []


def test_every_output_is_still_readable(measured) -> None:
    unreadable = [r.sample.name for r in measured.generated if not r.opens]
    assert unreadable == []


def test_concealed_payloads_stop_reaching_a_reader(measured) -> None:
    cleared, reachable = measured.hidden_cleared
    assert reachable > 0
    assert cleared == reachable


def test_nothing_is_taken_out_of_a_control_document(measured) -> None:
    assert [(name, edits) for name, edits in measured.controls if edits] == []


def test_the_report_says_what_the_figures_are_worth(measured) -> None:
    text = render_evaluation(measured)
    assert "learns the generator" in text
    assert GENERATED_CAVEAT[:40] in text.replace("\n", " ")


def test_an_absent_real_corpus_is_stated_not_hidden(measured) -> None:
    text = render_evaluation(measured).replace("\n", " ")
    assert NO_REAL_SAMPLES[:40] in text


def test_a_real_corpus_is_measured_when_there_is_one(
    corpus: dict[str, Path], tmp_path: Path
) -> None:
    real = tmp_path / "real"
    real.mkdir()
    (real / "sample.pdf").write_bytes(corpus["invisible_render_mode"].read_bytes())

    result = evaluate(real)

    assert [r.path.name for r in result.real] == ["sample.pdf"]
    assert result.real[0].findings == 1
    assert result.real[0].edits == 1
    assert result.real[0].text_changed
    assert result.real[0].opens
    assert REAL_CAVEAT[:40] in render_evaluation(result).replace("\n", " ")


def test_the_command_runs_and_prints(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["evaluate", "no-such-directory"]) == 0
    printed = capsys.readouterr().out
    assert "Generated corpus" in printed
    assert "Not measured at all" in printed
