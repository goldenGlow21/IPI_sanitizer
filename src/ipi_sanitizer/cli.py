"""Command line entry point.

Exit status is meant to be usable in a pipeline: 0 when nothing was found, 1 when
something was, 2 when the tool could not do its job.
"""

import argparse
from pathlib import Path

import pikepdf

from ipi_sanitizer.analysis import analyse
from ipi_sanitizer.findings import Confidence, Report
from ipi_sanitizer.report import write as write_report

CLEAN = 0
FOUND = 1
ERROR = 2

DESCRIPTION = """\
Find text a PDF hides from its reader but hands to a language model.

The input file is never modified. `scan` writes an HTML report and prints a
summary; it changes nothing else.
"""

EPILOG = """\
exit status:
  0  nothing concealed was found
  1  concealed content was found
  2  the file could not be read

examples:
  ipi-sanitizer scan contract.pdf
  ipi-sanitizer scan contract.pdf -o reports/contract.html
  ipi-sanitizer scan contract.pdf -q
"""


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    return _scan(arguments)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ipi-sanitizer",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser(
        "scan",
        help="report concealed content, changing nothing",
        description="Report concealed content. The input file is not modified.",
    )
    scan.add_argument("pdf", type=Path, help="the PDF to examine")
    scan.add_argument(
        "-o",
        "--output",
        type=Path,
        help="where to write the HTML report (default: <name>.report.html here)",
    )
    scan.add_argument(
        "-q", "--quiet", action="store_true", help="write the report, print nothing"
    )
    return parser


def _scan(arguments: argparse.Namespace) -> int:
    source: Path = arguments.pdf
    if not source.is_file():
        print(f"ipi-sanitizer: no such file: {source}")
        return ERROR

    try:
        report = analyse(source)
    except pikepdf.PdfError as error:
        print(f"ipi-sanitizer: cannot read {source} as a PDF: {error}")
        print("If the file is encrypted, decrypt it first and scan the result.")
        return ERROR

    destination = arguments.output or Path(f"{source.stem}.report.html")
    write_report(report, destination)

    if not arguments.quiet:
        _print_summary(report, destination)
    return FOUND if report.findings else CLEAN


def _print_summary(report: Report, destination: Path) -> None:
    for finding in report.findings:
        where = f"page {finding.location.page}"
        print(f"  {where:<9} {finding.confidence.value:<10} {finding.mechanism}")
        print(f'  {"":<9} {"":<10} "{_shorten(finding.payload)}"')

    total = len(report.findings)
    confirmed = sum(1 for f in report.findings if f.confidence is Confidence.CONFIRMED)
    if total:
        suspected = total - confirmed
        runs = "run" if total == 1 else "runs"
        print(
            f"\n{total} concealed {runs} ({confirmed} confirmed, {suspected} suspected)"
        )
    else:
        print("nothing concealed was found; see the report for what was not checked")
    print(f"report: {destination}")


def _shorten(payload: str, width: int = 60) -> str:
    flat = " ".join(payload.split())
    return flat if len(flat) <= width else flat[:width] + "..."


if __name__ == "__main__":
    raise SystemExit(main())
