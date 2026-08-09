"""Reads a PDF, removes what the policy marks, and writes the result elsewhere.

The input is opened read only and is never the destination. Keeping the original
untouched is what lets the policy default to removal.
"""

from dataclasses import dataclass
from pathlib import Path

import pikepdf

from ipi_sanitizer.detect import RULES, scan
from ipi_sanitizer.detect.rule import Rule
from ipi_sanitizer.findings import Report
from ipi_sanitizer.policy import Decision, decide_all
from ipi_sanitizer.sanitize.rewrite import remove_marked_runs


@dataclass(frozen=True)
class Sanitisation:
    source: Path
    destination: Path
    report: Report
    decisions: tuple[Decision, ...]
    removed: int


def sanitise(
    source: Path, destination: Path, rules: tuple[Rule, ...] = RULES
) -> Sanitisation:
    if _same_file(source, destination):
        raise ValueError(
            f"the sanitised file must be written somewhere else, not to {source}"
        )

    with pikepdf.open(source) as pdf:
        report = Report(source=source, findings=tuple(scan(pdf, rules)))
        decisions = decide_all(report.findings)
        removed = remove_marked_runs(pdf, decisions)
        destination.parent.mkdir(parents=True, exist_ok=True)
        pdf.save(destination)

    return Sanitisation(source, destination, report, decisions, removed)


def _same_file(source: Path, destination: Path) -> bool:
    return source.resolve() == destination.resolve()
