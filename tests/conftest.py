"""Shared fixtures.

The generated corpus is built once into a temporary directory, so no test writes
into the working tree.
"""

from pathlib import Path

import pytest

from ipi_sanitizer.corpus import ALL_SAMPLES, write_all


@pytest.fixture(scope="session")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    paths = write_all(ALL_SAMPLES, tmp_path_factory.mktemp("corpus"))
    return {sample.name: path for sample, path in zip(ALL_SAMPLES, paths, strict=True)}
