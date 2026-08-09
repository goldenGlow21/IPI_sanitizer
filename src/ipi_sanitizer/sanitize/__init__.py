"""Writes a copy of a document without the text the policy marked for removal."""

from ipi_sanitizer.sanitize.rewrite import remove_marked_runs
from ipi_sanitizer.sanitize.run import sanitise

__all__ = ["remove_marked_runs", "sanitise"]
