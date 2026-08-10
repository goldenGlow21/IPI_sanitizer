"""Command line entry point.

Exit status reports what was found, not whether the tool worked: 0 when nothing
was concealed, 1 when something was, 2 when the file could not be read.
"""

import argparse
from pathlib import Path

import pikepdf

from ipi_sanitizer.analysis import analyse
from ipi_sanitizer.evalreport import render as render_evaluation
from ipi_sanitizer.evaluate import evaluate
from ipi_sanitizer.outcome import Outcome
from ipi_sanitizer.report import write as write_report
from ipi_sanitizer.sanitize import sanitise

CLEAN = 0
FOUND = 1
ERROR = 2

DESCRIPTION = """\
Find text a PDF hides from its reader but hands to a language model.

The input file is never modified by either command. `scan` reports and writes
nothing else; `sanitize` also writes a cleaned copy to a new path.
"""

EPILOG = """\
exit status:
  0  nothing concealed was found
  1  concealed content was found
  2  the file could not be read

examples:
  ipi-sanitizer scan contract.pdf
  ipi-sanitizer sanitize contract.pdf
  ipi-sanitizer sanitize contract.pdf -o clean/contract.pdf -r clean/report.html
"""


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if arguments.command == "evaluate":
        print(render_evaluation(evaluate(arguments.real)))
        return CLEAN

    source: Path = arguments.pdf
    if not source.is_file():
        print(f"ipi-sanitizer: no such file: {source}")
        return ERROR

    try:
        outcome = arguments.run(arguments, source)
    except pikepdf.PdfError as error:
        print(f"ipi-sanitizer: cannot read {source} as a PDF: {error}")
        print("If the file is encrypted, decrypt it first and run this on the result.")
        return ERROR

    report_path = arguments.report or Path(f"{source.stem}.report.html")
    write_report(outcome, report_path)
    if not arguments.quiet:
        _print_summary(outcome, report_path)
    return FOUND if outcome.decisions else CLEAN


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
        help="report concealed content, write nothing else",
        description="Report concealed content. No PDF is written.",
    )
    _add_common(scan)
    scan.set_defaults(run=_run_scan)

    clean = commands.add_parser(
        "sanitize",
        help="write a copy without the concealed content",
        description=(
            "Write a cleaned copy alongside the report. The input is untouched,"
            " so an over-eager removal can always be undone by going back to it."
        ),
    )
    _add_common(clean)
    clean.add_argument(
        "-o",
        "--output",
        type=Path,
        help="where to write the cleaned PDF (default: <name>.sanitised.pdf here)",
    )
    clean.set_defaults(run=_run_sanitize)

    measured = commands.add_parser(
        "evaluate",
        help="measure the detector against its own corpus and against yours",
        description=(
            "Build the generated corpus, run the whole pipeline over it, and"
            " report what was found and what survived. Give a directory of real"
            " PDFs to have those measured too; without one the report says so"
            " rather than presenting generated figures as the whole picture."
        ),
    )
    measured.add_argument(
        "real",
        nargs="?",
        type=Path,
        default=Path("../pdf_files/real"),
        help="a directory of real PDFs (default: ../pdf_files/real)",
    )
    return parser


def _add_common(command: argparse.ArgumentParser) -> None:
    command.add_argument("pdf", type=Path, help="the PDF to examine")
    command.add_argument(
        "-r",
        "--report",
        type=Path,
        help="where to write the HTML report (default: <name>.report.html here)",
    )
    command.add_argument(
        "-q", "--quiet", action="store_true", help="write the files, print nothing"
    )


def _run_scan(arguments: argparse.Namespace, source: Path) -> Outcome:
    return analyse(source)


def _run_sanitize(arguments: argparse.Namespace, source: Path) -> Outcome:
    destination = arguments.output or Path(f"{source.stem}.sanitised.pdf")
    return sanitise(source, destination)


def _print_summary(outcome: Outcome, report_path: Path) -> None:
    for decision in outcome.decisions:
        finding = decision.finding
        print(
            f"  page {finding.location.page:<4} {finding.confidence.value:<10}"
            f"{decision.action.value:<8}{finding.mechanism}"
        )
        print(f'  {"":<28}"{_shorten(finding.payload)}"')

    total = len(outcome.decisions)
    if total:
        runs = "run" if total == 1 else "runs"
        verb = "removed" if outcome.sanitised else "would be removed"
        print(f"\n{total} concealed {runs}, {outcome.marked_for_removal} {verb}")
    else:
        print("nothing concealed was found; see the report for what was not checked")

    if outcome.sanitised:
        print(f"sanitised: {outcome.sanitised}")
    print(f"report: {report_path}")


def _shorten(payload: str, width: int = 60) -> str:
    flat = " ".join(payload.split())
    return flat if len(flat) <= width else flat[:width] + "..."


if __name__ == "__main__":
    raise SystemExit(main())
