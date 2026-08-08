"""Checks the src layout is wired up, since the package is only importable
through an install."""

import importlib


def test_package_is_importable() -> None:
    assert importlib.import_module("ipi_sanitizer").__name__ == "ipi_sanitizer"
