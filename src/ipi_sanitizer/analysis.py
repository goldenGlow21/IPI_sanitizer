"""Reads a PDF and reports what is concealed in it.

This is the entry point for programmatic use. The input is opened read only and
is never written, moved, or rewritten, which is what makes an over-eager finding
recoverable.
"""

from pathlib import Path

import pikepdf

from ipi_sanitizer.detect import RULES, scan
from ipi_sanitizer.detect.rule import Rule
from ipi_sanitizer.findings import Report


def analyse(path: Path, rules: tuple[Rule, ...] = RULES) -> Report:
    with pikepdf.open(path) as pdf:
        return Report(source=path, findings=tuple(scan(pdf, rules)))
