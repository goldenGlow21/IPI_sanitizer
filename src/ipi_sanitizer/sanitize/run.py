"""Reads a PDF, removes what the policy marks, and writes the result elsewhere.

The input is opened read only and is never the destination. Keeping the original
untouched is what lets the policy default to removal.
"""

from pathlib import Path

import pikepdf

from ipi_sanitizer.detect import RULES, scan
from ipi_sanitizer.detect.rule import Rule
from ipi_sanitizer.outcome import Outcome
from ipi_sanitizer.policy import decide_all
from ipi_sanitizer.sanitize.rewrite import remove_marked_runs


def sanitise(
    source: Path, destination: Path, rules: tuple[Rule, ...] = RULES
) -> Outcome:
    if source.resolve() == destination.resolve():
        raise ValueError(
            f"the sanitised file must be written somewhere else, not to {source}"
        )

    with pikepdf.open(source) as pdf:
        decisions = decide_all(tuple(scan(pdf, rules)))
        removed = remove_marked_runs(pdf, decisions)
        destination.parent.mkdir(parents=True, exist_ok=True)
        pdf.save(destination)

    return Outcome(
        source=source, decisions=decisions, sanitised=destination, removed=removed
    )
