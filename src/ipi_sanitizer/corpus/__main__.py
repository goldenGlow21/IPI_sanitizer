"""Writes the generated corpus.

Usage: python -m ipi_sanitizer.corpus <directory>
"""

import sys
from pathlib import Path

from ipi_sanitizer.corpus import ALL_SAMPLES, write_all


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    for path in write_all(ALL_SAMPLES, Path(argv[0])):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
