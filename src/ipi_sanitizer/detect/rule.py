"""The shape every detection rule has.

A rule sees one text run and its page, and either reports concealment or says
nothing. It never sees the document as a whole, so rules stay independent and a
new one is an addition.
"""

from collections.abc import Callable

from ipi_sanitizer.detect.context import PageContext
from ipi_sanitizer.findings import Finding
from ipi_sanitizer.walk import TextRun

Rule = Callable[[TextRun, PageContext], Finding | None]
