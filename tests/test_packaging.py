"""Checks that the installed package is importable.

The project uses a src layout, so the package is only importable through an
install. A failure here means the packaging configuration or the editable install
is wrong, not that any sanitisation behaviour is broken.
"""

import importlib


def test_package_is_importable() -> None:
    module = importlib.import_module("ipi_sanitizer")
    assert module.__name__ == "ipi_sanitizer"
