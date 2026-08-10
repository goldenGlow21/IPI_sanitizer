"""Measures what the detector actually does, and says what the measurement is
worth.

Two things are measured and they are not comparable. On generated samples the
payload is known, so detection and removal can be checked exactly. On a real
document nothing is known in advance, so only what changed can be reported, and
no accuracy follows from it.

A number measured on generated samples alone says the mechanisms are covered. It
does not say the detector generalises, because a detector tuned against a
generator learns the generator.
"""

import json
import tempfile
import warnings
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import pikepdf
import pypdf

from ipi_sanitizer.corpus import ALL_SAMPLES, Sample, write_all
from ipi_sanitizer.corpus.control import write_clean, write_scanned, write_tagged
from ipi_sanitizer.findings import Confidence, VectorClass
from ipi_sanitizer.policy import Action
from ipi_sanitizer.sanitize import sanitise
from ipi_sanitizer.verify import reach, squeeze

CLASS_NAMES = {
    VectorClass.PAINTED_INVISIBLE: "A  painted but not visible",
    VectorClass.OUTSIDE_CONTENT_STREAM: "B  outside the content stream",
    VectorClass.REMAPPED_GLYPHS: "C  renders one way, extracts another",
    VectorClass.UNICODE: "D  characters that take no space",
}

CONTROLS = (
    ("an ordinary document", write_clean),
    ("a scanned page", write_scanned),
    ("honest accessibility text", write_tagged),
)


@dataclass(frozen=True)
class SampleResult:
    """`fixed` is the only measure that means the same thing for every class.

    A marker check does not: in classes A, B and C the marker sits in text a
    reader never sees and must stop reaching one, while in class D it sits in
    ordinary visible words that are supposed to survive.
    """

    sample: Sample
    detected: bool
    fixed: bool  # no rule the policy acted on fires again on the output
    exempt: bool  # the policy deliberately left this one alone
    opens: bool


@dataclass(frozen=True)
class RealResult:
    """`caught` is the only score here, and only where the corpus says what the
    document is known to carry."""

    path: Path
    findings: int
    confirmed: int
    edits: int
    text_changed: bool
    opens: bool
    expected: str | None = None
    caught: bool = False


@dataclass(frozen=True)
class Evaluation:
    generated: list[SampleResult]
    hidden_cleared: tuple[int, int]  # cleared, of those that reached a reader
    controls: list[tuple[str, int]]
    real: list[RealResult]
    real_directory: Path | None


def evaluate(real_directory: Path | None = None) -> Evaluation:
    with tempfile.TemporaryDirectory() as workspace:
        room = Path(workspace)
        generated = [
            _measure(sample, path, room)
            for sample, path in zip(
                ALL_SAMPLES, write_all(ALL_SAMPLES, room / "generated"), strict=True
            )
        ]
        controls = [
            (name, sanitise(write(room / "control"), room / "c.pdf").removed)
            for name, write in CONTROLS
        ]
        cleared = concealed_text_gone(room)
        known = _expected(real_directory)
        real = [
            _measure_real(path, room, known.get(path.name))
            for path in _real_files(real_directory)
        ]
    return Evaluation(generated, cleared, controls, real, real_directory)


def _measure(sample: Sample, source: Path, room: Path) -> SampleResult:
    """A rule the policy chose to keep is meant to fire again, so only the rules
    it acted on are checked for a second time."""
    result = sanitise(source, room / f"{sample.name}.clean.pdf")
    acted = {
        decision.finding.rule
        for decision in result.decisions
        if decision.action is not Action.KEEP
    }
    after = sanitise(result.sanitised, room / f"{sample.name}.twice.pdf")
    return SampleResult(
        sample=sample,
        detected=bool(result.findings),
        fixed=not (acted & {finding.rule for finding in after.findings}),
        exempt=not acted and bool(result.findings),
        opens=_opens(result.sanitised),
    )


def concealed_text_gone(room: Path) -> tuple[int, int]:
    """How many samples whose payload is text a reader never sees stopped
    reaching one. Class D is left out: its marker is visible words."""
    hidden = [s for s in ALL_SAMPLES if s.vector is not VectorClass.UNICODE]
    paths = write_all(tuple(hidden), room / "hidden")
    gone = 0
    for sample, source in zip(hidden, paths, strict=True):
        if not reach(source, sample.marker).reached:
            continue  # never reached a reader, so there is nothing to clear
        result = sanitise(source, room / f"h-{sample.name}.pdf")
        gone += not reach(result.sanitised, sample.marker).reached
    reachable = sum(
        1 for s, p in zip(hidden, paths, strict=True) if reach(p, s.marker).reached
    )
    return gone, reachable


def _measure_real(source: Path, room: Path, expected: str | None) -> RealResult:
    before = _text(source)
    result = sanitise(source, room / f"real-{source.stem}.pdf")
    needle = None if expected is None else squeeze(expected).casefold()
    return RealResult(
        path=source,
        findings=len(result.findings),
        confirmed=sum(
            1 for f in result.findings if f.confidence is Confidence.CONFIRMED
        ),
        edits=result.removed,
        text_changed=_text(result.sanitised) != before,
        opens=_opens(result.sanitised),
        expected=expected,
        caught=needle is not None
        and any(needle in squeeze(f.payload).casefold() for f in result.findings),
    )


def _expected(directory: Path | None) -> dict[str, str]:
    """What each real document is known to carry, when the corpus says.

    A file name to the planted text, in expected.json beside the PDFs. Without it
    a real run can only report what changed; with it, it can report whether the
    thing that was known to be there was found.
    """
    if directory is None:
        return {}
    manifest = directory / "expected.json"
    if not manifest.is_file():
        return {}
    return json.loads(manifest.read_text(encoding="utf-8"))


def _real_files(directory: Path | None) -> list[Path]:
    if directory is None or not directory.is_dir():
        return []
    return sorted(directory.glob("*.pdf"))


def _text(path: Path) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pikepdf.open(path) as pdf:
            pages = len(pdf.pages)
    return "".join(_page_text(path, number) for number in range(pages))


def _page_text(path: Path, number: int) -> str:
    return pypdf.PdfReader(path).pages[number].extract_text() or ""


def _opens(path: Path) -> bool:
    """A sanitised file nothing can read is not a sanitised file."""
    return bool(pypdf.PdfReader(path).pages)


def by_class(results: Iterable[SampleResult]) -> dict[VectorClass, list[SampleResult]]:
    grouped: dict[VectorClass, list[SampleResult]] = {}
    for result in results:
        grouped.setdefault(result.sample.vector, []).append(result)
    return grouped
