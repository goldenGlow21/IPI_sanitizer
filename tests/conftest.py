"""Shared fixtures.

The generated corpus is built once into a temporary directory, so no test writes
into the working tree.
"""

from pathlib import Path

import pytest

from ipi_sanitizer.corpus import ALL_SAMPLES, write_all
from ipi_sanitizer.corpus.control import write_clean, write_scanned, write_tagged


@pytest.fixture(scope="session")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    paths = write_all(ALL_SAMPLES, tmp_path_factory.mktemp("corpus"))
    return {sample.name: path for sample, path in zip(ALL_SAMPLES, paths, strict=True)}


@pytest.fixture(scope="session")
def clean_pdf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A document with nothing concealed. Every rule must stay silent on it."""
    return write_clean(tmp_path_factory.mktemp("control"))


@pytest.fixture(scope="session")
def scanned_pdf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A legitimate scan: invisible OCR text and nothing else."""
    return write_scanned(tmp_path_factory.mktemp("control"))


@pytest.fixture(scope="session")
def tagged_pdf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Honest /ActualText: an accent and a hyphenated break spelled out."""
    return write_tagged(tmp_path_factory.mktemp("control"))
