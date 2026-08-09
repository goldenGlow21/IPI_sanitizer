"""Reads a PDF and reports what is concealed in it, changing nothing.

The input is opened read only and is never written, moved, or rewritten. The
decisions returned are what sanitising would do, not what it did.
"""

from pathlib import Path

import pikepdf

from ipi_sanitizer.detect import RULES, scan
from ipi_sanitizer.detect.rule import Rule
from ipi_sanitizer.outcome import Outcome
from ipi_sanitizer.policy import decide_all


def analyse(path: Path, rules: tuple[Rule, ...] = RULES) -> Outcome:
    with pikepdf.open(path) as pdf:
        return Outcome(source=path, decisions=decide_all(tuple(scan(pdf, rules))))
