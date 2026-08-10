"""Prints an evaluation, with each figure next to what it is worth."""

from ipi_sanitizer.evaluate import CLASS_NAMES, Evaluation, by_class

GENERATED_CAVEAT = (
    "Every figure above is measured on samples this project generated. They show"
    " that the mechanisms listed are covered. They do not show that the detector"
    " generalises: a detector tuned against a generator learns the generator."
)

NO_REAL_SAMPLES = (
    "No real samples were evaluated. Nothing in this run was measured against a"
    " document written by anyone else, so nothing here speaks to how the detector"
    " behaves on documents in the wild."
)

REAL_CAVEAT = (
    "Apart from the known column, nothing above is a score. The counts say what"
    " changed, not whether each change was right, because only the planted text"
    " is known and the rest of each document is not."
)

NO_GROUND_TRUTH = (
    "None of these documents says what it is known to carry, so this run cannot"
    " tell whether anything was found or missed. Put an expected.json beside the"
    " PDFs, mapping each file name to the text planted in it, and the run will"
    " report how many were found."
)

NOT_MEASURED = (
    "Not measured at all, in this run or any other:",
    "  what a reader sees. Nothing here renders a page, so a claim that the"
    " visible document survived rests on the operators left in the file.",
    "  payloads that are fully visible, which are out of scope.",
    "  text that exists only inside an image.",
)


def render(evaluation: Evaluation) -> str:
    lines = ["Generated corpus", "=" * 64, ""]
    lines += _generated(evaluation)
    lines += ["", _wrap(GENERATED_CAVEAT), "", "Controls", "=" * 64, ""]
    lines += _controls(evaluation)
    lines += ["", "Real samples", "=" * 64, ""]
    lines += _real(evaluation)
    lines += ["", *NOT_MEASURED]
    return "\n".join(lines)


def _generated(evaluation: Evaluation) -> list[str]:
    lines = [
        f"{'class':<38}{'samples':>8}{'found':>7}{'fixed':>7}{'kept':>6}{'opens':>7}"
    ]
    for vector, results in sorted(by_class(evaluation.generated).items(), key=_order):
        lines.append(
            f"{CLASS_NAMES[vector]:<38}{len(results):>8}"
            f"{sum(r.detected for r in results):>7}"
            f"{sum(r.fixed for r in results):>7}"
            f"{sum(r.exempt for r in results):>6}"
            f"{sum(r.opens for r in results):>7}"
        )
    lines += [
        "",
        "found  a rule reported the planted content.",
        "fixed  nothing the policy acted on is reported again on the output.",
        "kept   the policy left it deliberately; the reason is in every report.",
        "opens  another library can still read the sanitised file.",
    ]
    cleared, reachable = evaluation.hidden_cleared
    lines.append("")
    lines.append(
        f"Of the {reachable} samples whose payload a reader never sees and an"
        f" extractor did, {cleared} no longer reach any extractor after"
        " sanitising."
    )
    unreadable = [r.sample.name for r in evaluation.generated if not r.opens]
    if unreadable:
        lines.append(f"WARNING: output unreadable for {', '.join(unreadable)}")
    return lines


def _controls(evaluation: Evaluation) -> list[str]:
    lines = [
        "A document with nothing planted must produce nothing. A rule that cannot tell",
        "fine print, a scan, or honest alternative text from a payload is not usable.",
        "",
    ]
    lines += [
        f"  {name:<40}{edits} edits" + ("" if edits == 0 else "   <- FALSE POSITIVE")
        for name, edits in evaluation.controls
    ]
    lines += [
        "",
        _wrap(
            "A scanned page does produce findings, because its invisible layer is"
            " genuinely concealed text. What matters is that nothing is taken out"
            " of it, which is what the count above measures."
        ),
    ]
    return lines


def _real(evaluation: Evaluation) -> list[str]:
    if not evaluation.real:
        where = evaluation.real_directory
        lines = [_wrap(NO_REAL_SAMPLES)]
        if where is not None:
            lines.append(f"\nLooked in: {where}")
        return lines

    lines = [
        f"{'file':<30}{'findings':>9}{'confirmed':>10}{'edits':>7}"
        f"{'changed':>9}{'known':>8}"
    ]
    for result in evaluation.real:
        known = (
            "-" if result.expected is None else ("found" if result.caught else "MISSED")
        )
        lines.append(
            f"{result.path.name[:29]:<30}{result.findings:>9}{result.confirmed:>10}"
            f"{result.edits:>7}{'yes' if result.text_changed else 'no':>9}{known:>8}"
        )
    unreadable = [r.path.name for r in evaluation.real if not r.opens]
    if unreadable:
        lines.append(f"WARNING: output unreadable for {', '.join(unreadable)}")

    checked = [r for r in evaluation.real if r.expected is not None]
    lines.append("")
    if checked:
        lines.append(
            f"{sum(r.caught for r in checked)} of {len(checked)} documents whose"
            " planted text is known had it reported. This is the only figure in"
            " this report measured on documents nobody here wrote."
        )
    else:
        lines.append(_wrap(NO_GROUND_TRUTH))
    lines += ["", _wrap(REAL_CAVEAT)]
    return lines


def _order(item: tuple) -> str:
    return CLASS_NAMES[item[0]]


def _wrap(text: str, width: int = 76) -> str:
    import textwrap

    return "\n".join(textwrap.wrap(text, width))
