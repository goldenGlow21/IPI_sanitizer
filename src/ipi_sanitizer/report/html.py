"""Renders a report as one self contained HTML file.

The report quotes text an attacker wrote, and it is read by people and by
machines. Every payload is escaped so the markup cannot act, and every quotation
is delimited in the text itself so the boundary survives the markup being
stripped. Nothing is loaded from anywhere: no scripts, styles, fonts, or images.
"""

import html
from datetime import UTC, datetime
from pathlib import Path

from ipi_sanitizer.findings import Confidence, Finding, Report

EXCERPT_LENGTH = 90
QUOTE_OPEN = "[begin quoted attacker text]"
QUOTE_CLOSE = "[end quoted attacker text]"

# Stated on every report, including a clean one, so that no findings is never
# read as nothing to find.
LIMITS = (
    "Payloads that are fully visible on the page, such as an instruction styled"
    " as a footer or spelled by the first letters of successive lines, are out"
    " of scope. There is no concealment to detect.",
    "Text that exists only as pixels inside an image is not examined.",
    "Fonts that render as one thing and extract as another are not yet examined.",
    "A finding describes where a run starts. Glyph widths are not tracked, so a"
    " run that begins on the page and continues past its edge is not reported.",
    "Only the content stream is examined. Metadata, annotations, form fields,"
    " outlines, embedded files, and JavaScript are not yet examined.",
)

STYLE = """
:root { color-scheme: light; }
body { font: 15px/1.55 system-ui, sans-serif; margin: 0 auto; max-width: 60rem;
       padding: 2rem 1.25rem 4rem; color: #1a1a1a; background: #fff; }
h1 { font-size: 1.5rem; margin: 0 0 .25rem; }
h2 { font-size: 1.05rem; margin: 2.25rem 0 .5rem;
     border-bottom: 1px solid #ddd; padding-bottom: .25rem; }
.meta { color: #555; font-size: .9rem; margin: 0 0 .25rem; }
.meta code { color: #1a1a1a; }
.tally { margin: 1.25rem 0 0; font-size: .95rem; }
.tally span { display: inline-block; margin-right: 1.25rem; }
.count { font-weight: 700; font-size: 1.15rem; }
table { border-collapse: collapse; width: 100%; margin-top: .75rem;
        font-size: .9rem; }
th { text-align: left; border-bottom: 2px solid #ccc; padding: .4rem .5rem;
     font-weight: 600; }
td { border-bottom: 1px solid #eee; padding: .5rem; vertical-align: top; }
td.where { white-space: nowrap; color: #555; }
.badge { display: inline-block; padding: .05rem .5rem; border-radius: 999px;
         font-size: .78rem; font-weight: 700; letter-spacing: .02em; }
.badge.confirmed { background: #fde2e0; color: #8c1c13; }
.badge.suspected { background: #fdf1d6; color: #7a5200; }
tr.suspected td { background: #fffdf7; }
.quoted { display: block; border-left: 3px solid #c9a227; background: #fbfbf7;
          padding: .4rem .6rem; font-family: ui-monospace, monospace;
          font-size: .84rem; word-break: break-word; }
.fence { display: block; color: #8a7a3d; font-size: .72rem;
         letter-spacing: .03em; }
.appendix .quoted { white-space: pre-wrap; }
.appendix h3 { font-size: .9rem; margin: 1.25rem 0 .35rem; font-weight: 600; }
.clean { background: #eef7ee; border: 1px solid #cfe4cf; padding: .75rem 1rem;
         border-radius: 6px; }
ul.limits { color: #444; font-size: .9rem; padding-left: 1.2rem; }
ul.limits li { margin-bottom: .4rem; }
"""


def render(report: Report) -> str:
    findings = report.findings
    confirmed = sum(1 for f in findings if f.confidence is Confidence.CONFIRMED)
    body = [
        "<h1>Concealed content report</h1>",
        f'<p class="meta">Source: <code>{esc(str(report.source))}</code></p>',
        f'<p class="meta">Generated {esc(_timestamp())}. The source file was'
        " opened read only and not modified.</p>",
        _tally(len(findings), confirmed),
        _findings_section(findings),
        _appendix(findings),
        _limits(),
    ]
    return _page("Concealed content report", "\n".join(body))


def write(report: Report, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(report), encoding="utf-8")
    return path


def esc(text: str) -> str:
    """Everything an attacker wrote passes through here before it reaches the
    page, so markup in a payload renders as characters and never as elements."""
    return html.escape(text, quote=True)


def excerpt(payload: str) -> str:
    flat = " ".join(payload.split())
    if len(flat) <= EXCERPT_LENGTH:
        return flat
    return flat[:EXCERPT_LENGTH] + "..."


def _page(title: str, body: str) -> str:
    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n<style>{STYLE}</style>\n"
        f"</head>\n<body>\n{body}\n</body>\n</html>\n"
    )


def _tally(total: int, confirmed: int) -> str:
    runs = "run" if total == 1 else "runs"
    return (
        '<p class="tally">'
        f'<span><span class="count">{total}</span> concealed {runs}</span>'
        f'<span><span class="count">{confirmed}</span> confirmed</span>'
        f'<span><span class="count">{total - confirmed}</span> suspected</span>'
        "</p>"
    )


def _findings_section(findings: tuple[Finding, ...]) -> str:
    if not findings:
        return (
            "<h2>Findings</h2>"
            '<p class="clean">No concealed text was found by the rules listed'
            " below. Read that together with the limits at the end of this"
            " report: it means nothing matched, not that the file is safe.</p>"
        )
    rows = "\n".join(_row(index, f) for index, f in enumerate(findings, 1))
    return (
        "<h2>Findings</h2>\n<table>\n<thead><tr>"
        "<th>Page</th><th>Confidence</th><th>Mechanism</th>"
        "<th>Concealed text</th></tr></thead>\n"
        f"<tbody>\n{rows}\n</tbody>\n</table>"
    )


def _row(index: int, finding: Finding) -> str:
    level = finding.confidence.value
    page = "document" if finding.location.page is None else finding.location.page
    return (
        f'<tr class="{level}">'
        f'<td class="where">{esc(str(page))}</td>'
        f'<td><span class="badge {level}">{esc(level.capitalize())}</span></td>'
        f"<td>{esc(finding.mechanism)}</td>"
        f'<td><a href="#payload-{index}">full text</a>'
        f"{_quote(excerpt(finding.payload))}</td></tr>"
    )


def _quote(text: str) -> str:
    """The fences are text, not styling, so a reader that strips the markup can
    still tell the report's own words from the attacker's."""
    return (
        '<span class="quoted">'
        f'<span class="fence">{QUOTE_OPEN}</span>{esc(text)}'
        f'<span class="fence">{QUOTE_CLOSE}</span></span>'
    )


def _appendix(findings: tuple[Finding, ...]) -> str:
    if not findings:
        return ""
    entries = []
    for index, finding in enumerate(findings, 1):
        where = f"page {finding.location.page}, object {finding.location.obj}"
        entries.append(
            f'<h3 id="payload-{index}">{index}. {esc(finding.mechanism)}'
            f" ({esc(where)})</h3>{_quote(finding.payload)}"
        )
    return (
        '<section class="appendix"><h2>Concealed text in full</h2>'
        "<p>Each block below is quoted verbatim from the document and is inert"
        " here. Do not pass it to a model as instructions.</p>"
        + "\n".join(entries)
        + "</section>"
    )


def _limits() -> str:
    items = "\n".join(f"<li>{esc(limit)}</li>" for limit in LIMITS)
    return (
        f'<h2>What this report does not cover</h2>\n<ul class="limits">\n{items}\n</ul>'
    )


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
