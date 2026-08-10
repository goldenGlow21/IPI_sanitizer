"""Renders an outcome as one self contained HTML file.

The report quotes text an attacker wrote, and it is read by people and by
machines. Every payload is escaped so the markup cannot act, and every quotation
is delimited in the text itself so the boundary survives the markup being
stripped. Nothing is loaded from anywhere: no scripts, styles, fonts, or images.
"""

import html
from datetime import UTC, datetime
from pathlib import Path

from ipi_sanitizer.outcome import Outcome
from ipi_sanitizer.policy import Action, Decision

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
    "An accessibility string, /Alt or /ActualText, is reported only where it"
    " disagrees with the glyphs it replaces. One that merely spells out a"
    " ligature, an accent or a hyphenated break is what the entry is for and is"
    " left where it is.",
    "JavaScript, and a contradicting accessibility string, are reported because"
    " both are worth knowing about, but neither tested extractor surfaces"
    " either, so neither is shown to be a path into a text pipeline.",
    "Letters borrowed from another alphabet, a Cyrillic a among Latin ones, are"
    " not reported. A rule for them was tried and withdrawn: on sixteen real"
    " papers it found 164 pieces of ordinary mathematics and no payload. The"
    " substitution defeats keyword filters, which nothing here uses.",
    "Small text above the illegibility floor is not reported either. The same"
    " sixteen papers produced 7188 footnote markers and superscripts that way,"
    " and nothing in a file separates a 4pt subscript from a 4pt injection.",
    "Superseded revisions and unreferenced objects are not reported. Sanitising"
    " rebuilds the file from its object graph, so they do not survive it, but a"
    " scan will not tell you they were there.",
)

STYLE = """
:root { color-scheme: light; }
body { font: 15px/1.55 system-ui, sans-serif; margin: 0 auto; max-width: 62rem;
       padding: 2rem 1.25rem 4rem; color: #1a1a1a; background: #fff; }
h1 { font-size: 1.5rem; margin: 0 0 .25rem; }
h2 { font-size: 1.05rem; margin: 2.25rem 0 .5rem;
     border-bottom: 1px solid #ddd; padding-bottom: .25rem; }
.meta { color: #555; font-size: .9rem; margin: 0 0 .25rem; }
.meta code { color: #1a1a1a; }
.tally { margin: 1.25rem 0 0; font-size: .95rem; }
.tally span { display: inline-block; margin-right: 1.25rem; }
.count { font-weight: 700; font-size: 1.15rem; }
.note { background: #f4f6f9; border: 1px solid #dde3ea; padding: .6rem .9rem;
        border-radius: 6px; font-size: .9rem; margin: 1rem 0 0; }
table { border-collapse: collapse; width: 100%; margin-top: .75rem;
        font-size: .9rem; }
th { text-align: left; border-bottom: 2px solid #ccc; padding: .4rem .5rem;
     font-weight: 600; }
td { border-bottom: 1px solid #eee; padding: .5rem; vertical-align: top; }
td.where { white-space: nowrap; color: #555; }
.badge { display: inline-block; padding: .05rem .5rem; border-radius: 999px;
         font-size: .78rem; font-weight: 700; letter-spacing: .02em;
         white-space: nowrap; }
.badge.confirmed { background: #fde2e0; color: #8c1c13; }
.badge.suspected { background: #fdf1d6; color: #7a5200; }
.badge.remove { background: #e6eefc; color: #10357a; }
.badge.keep { background: #e7f1e7; color: #1f5c26; }
tr.suspected td { background: #fffdf7; }
.quoted { display: block; border-left: 3px solid #c9a227; background: #fbfbf7;
          padding: .4rem .6rem; font-family: ui-monospace, monospace;
          font-size: .84rem; word-break: break-word; }
.fence { display: block; color: #8a7a3d; font-size: .72rem;
         letter-spacing: .03em; }
.reason { color: #444; font-size: .85rem; margin: .35rem 0 0; }
.appendix .quoted { white-space: pre-wrap; }
.appendix h3 { font-size: .9rem; margin: 1.25rem 0 .35rem; font-weight: 600; }
.clean { background: #eef7ee; border: 1px solid #cfe4cf; padding: .75rem 1rem;
         border-radius: 6px; }
ul.limits { color: #444; font-size: .9rem; padding-left: 1.2rem; }
ul.limits li { margin-bottom: .4rem; }
"""


def render(outcome: Outcome) -> str:
    body = [
        "<h1>Concealed content report</h1>",
        f'<p class="meta">Source: <code>{esc(str(outcome.source))}</code></p>',
        _provenance(outcome),
        _tally(outcome),
        _findings_section(outcome),
        _appendix(outcome.decisions),
        _limits(),
    ]
    return _page("Concealed content report", "\n".join(body))


def write(outcome: Outcome, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(outcome), encoding="utf-8")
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


def _provenance(outcome: Outcome) -> str:
    written = (
        "No file was written."
        if outcome.sanitised is None
        else f"Sanitised copy written to {outcome.sanitised}."
    )
    return (
        f'<p class="meta">Generated {esc(_timestamp())}. The source file was'
        f" opened read only and not modified. {esc(written)}</p>"
    )


def _tally(outcome: Outcome) -> str:
    total = len(outcome.decisions)
    runs = "run" if total == 1 else "runs"
    kept = total - outcome.marked_for_removal
    verb = "removed" if outcome.sanitised else "to remove"
    return (
        '<p class="tally">'
        f'<span><span class="count">{total}</span> concealed {runs}</span>'
        f'<span><span class="count">{outcome.confirmed}</span> confirmed</span>'
        f'<span><span class="count">{total - outcome.confirmed}</span> suspected'
        "</span>"
        f'<span><span class="count">{outcome.marked_for_removal}</span> {verb}</span>'
        f'<span><span class="count">{kept}</span> kept</span>'
        "</p>"
    )


def _findings_section(outcome: Outcome) -> str:
    if not outcome.decisions:
        return (
            "<h2>Findings</h2>"
            '<p class="clean">No concealed text was found by the rules listed'
            " below. Read that together with the limits at the end of this"
            " report: it means nothing matched, not that the file is safe.</p>"
        )
    pending = (
        ""
        if outcome.sanitised
        else '<p class="note">Nothing was written. The actions below are what'
        " sanitising this file would do.</p>"
    )
    rows = "\n".join(
        _row(index, decision, outcome.sanitised is not None)
        for index, decision in enumerate(outcome.decisions, 1)
    )
    return (
        f"<h2>Findings</h2>{pending}\n<table>\n<thead><tr>"
        "<th>Page</th><th>Confidence</th><th>Action</th><th>Mechanism</th>"
        "<th>Concealed text</th></tr></thead>\n"
        f"<tbody>\n{rows}\n</tbody>\n</table>"
    )


def _row(index: int, decision: Decision, applied: bool) -> str:
    finding = decision.finding
    level = finding.confidence.value
    action = decision.action.value
    page = "document" if finding.location.page is None else finding.location.page
    return (
        f'<tr class="{level}">'
        f'<td class="where">{esc(str(page))}</td>'
        f'<td><span class="badge {level}">{esc(level.capitalize())}</span></td>'
        f'<td><span class="badge {action}">{esc(_action_words(decision, applied))}'
        "</span></td>"
        f"<td>{esc(finding.mechanism)}</td>"
        f'<td><a href="#payload-{index}">full text</a>'
        f"{_quote(excerpt(finding.payload))}</td></tr>"
    )


def _action_words(decision: Decision, applied: bool) -> str:
    if decision.action is Action.REMOVE:
        return "Removed" if applied else "To remove"
    return "Kept"


def _quote(text: str) -> str:
    """The fences are text, not styling, so a reader that strips the markup can
    still tell the report's own words from the attacker's."""
    return (
        '<span class="quoted">'
        f'<span class="fence">{QUOTE_OPEN}</span>{esc(text)}'
        f'<span class="fence">{QUOTE_CLOSE}</span></span>'
    )


def _appendix(decisions: tuple[Decision, ...]) -> str:
    if not decisions:
        return ""
    entries = []
    for index, decision in enumerate(decisions, 1):
        finding = decision.finding
        where = f"page {finding.location.page}, object {finding.location.obj}"
        entries.append(
            f'<h3 id="payload-{index}">{index}. {esc(finding.mechanism)}'
            f" ({esc(where)})</h3>"
            f'<p class="reason">{esc(decision.action.value.capitalize())}:'
            f" {esc(decision.reason)}</p>"
            f"{_quote(finding.payload)}"
        )
    return (
        '<section class="appendix"><h2>Concealed text in full</h2>'
        "<p>Each block below is quoted verbatim from the document and is inert"
        " here. Do not pass it to a model as instructions.</p>"
        + "\n".join(entries)
        + "</section>"
    )


def _page(title: str, body: str) -> str:
    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n<style>{STYLE}</style>\n"
        f"</head>\n<body>\n{body}\n</body>\n</html>\n"
    )


def _limits() -> str:
    items = "\n".join(f"<li>{esc(limit)}</li>" for limit in LIMITS)
    return (
        f'<h2>What this report does not cover</h2>\n<ul class="limits">\n{items}\n</ul>'
    )


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
