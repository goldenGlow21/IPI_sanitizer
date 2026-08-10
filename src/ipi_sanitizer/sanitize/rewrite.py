"""Takes the marked content out of a document.

Text painted on a page lives in a content stream, so a run is removed by dropping
the operator that shows it. Everything in class B lives in a dictionary, so it is
removed by unsetting the entry that holds it. Both are the smallest edit that
removes the text: nothing around either one moves.
"""

from collections import defaultdict

import pikepdf
from pikepdf import ContentStreamInstruction, Operator

from ipi_sanitizer.policy import Action, Decision

SHOW_OPERATORS = frozenset({"Tj", "TJ", "'", '"'})


def remove_marked(pdf: pikepdf.Pdf, decisions: tuple[Decision, ...]) -> int:
    """Applies every edit the policy asked for. Returns how many were made."""
    return remove_marked_runs(pdf, decisions) + remove_marked_entries(pdf, decisions)


def remove_marked_runs(pdf: pikepdf.Pdf, decisions: tuple[Decision, ...]) -> int:
    """Drops the runs marked for removal and repairs the ones marked for
    rewriting. Both edit one operator and leave the rest of the stream alone."""
    edited = 0
    containers = set(_by_container(decisions, Action.REMOVE)) | set(
        _by_container(decisions, Action.REWRITE)
    )
    for reference in containers:
        edited += _edit(
            pdf,
            pdf.get_object(*_objgen(reference)),
            drops=_by_container(decisions, Action.REMOVE).get(reference, {}),
            repairs=_by_container(decisions, Action.REWRITE).get(reference, {}),
        )
    return edited


def remove_marked_entries(pdf: pikepdf.Pdf, decisions: tuple[Decision, ...]) -> int:
    """Unsets the dictionary entries the policy marked. An entry two rules both
    name is only counted once, because the file only loses it once."""
    removed = 0
    for reference, keys in _targets(decisions, "key").items():
        container = pdf.get_object(*_objgen(reference))
        removed += sum(_unset(container, key) for key in sorted(keys))
    return removed


def _unset(container: pikepdf.Object, key: str) -> bool:
    """Follows a key path and drops the last entry. Returns whether anything
    went: two rules can name the same entry, and the file only loses it once."""
    *parents, last = key.lstrip("/").split("/")
    target = container
    for parent in parents:
        target = target.get(f"/{parent}")
        if target is None:
            return False
    if f"/{last}" not in target:
        return False
    del target[f"/{last}"]
    return True


def replacement(
    instruction: ContentStreamInstruction,
) -> list[ContentStreamInstruction]:
    """What stands in for a show operator once its text is gone.

    Tj and TJ only draw, so nothing replaces them. The quote operators also move
    to the next line and, in the case of the double quote, set word and character
    spacing; those effects belong to the text around them and are kept.
    """
    operator = str(instruction.operator)
    if operator == "'":
        return [_operation([], "T*")]
    if operator == '"':
        word, character, _text = instruction.operands
        return [
            _operation([word], "Tw"),
            _operation([character], "Tc"),
            _operation([], "T*"),
        ]
    return []


def _targets(decisions: tuple[Decision, ...], field: str) -> dict[str, set]:
    targets: dict[str, set] = defaultdict(set)
    for decision in decisions:
        location = decision.finding.location
        where = getattr(location, field)
        if decision.action is Action.REMOVE and where is not None:
            targets[location.obj].add(where)
    return targets


def _by_container(
    decisions: tuple[Decision, ...], action: Action
) -> dict[str, dict[int, bytes | None]]:
    """Instruction index to replacement, grouped by the stream that holds it."""
    grouped: dict[str, dict[int, bytes | None]] = defaultdict(dict)
    for decision in decisions:
        location = decision.finding.location
        if decision.action is action and location.instruction is not None:
            grouped[location.obj][location.instruction] = decision.finding.replacement
    return grouped


def repaired(
    instruction: ContentStreamInstruction, text: bytes
) -> ContentStreamInstruction:
    """The same operator showing cleaned codes.

    A TJ array is collapsed to one string, so the kerning it carried between its
    pieces is lost. The alternative is guessing which piece each dropped code
    belonged to, and a wrong guess moves visible text.
    """
    operator = str(instruction.operator)
    shown = pikepdf.String(text)
    if operator == "TJ":
        return _operation([pikepdf.Array([shown])], operator)
    if operator == '"':
        word, character, _old = instruction.operands
        return _operation([word, character, shown], operator)
    return _operation([shown], operator)


def _edit(
    pdf: pikepdf.Pdf,
    container: pikepdf.Object,
    drops: dict[int, bytes | None],
    repairs: dict[int, bytes | None],
) -> int:
    kept: list[ContentStreamInstruction] = []
    edited = 0
    for index, instruction in enumerate(pikepdf.parse_content_stream(container)):
        if str(instruction.operator) not in SHOW_OPERATORS:
            kept.append(instruction)
        elif index in drops:
            kept.extend(replacement(instruction))
            edited += 1
        elif index in repairs:
            kept.append(repaired(instruction, repairs[index] or b""))
            edited += 1
        else:
            kept.append(instruction)

    data = pikepdf.unparse_content_stream(kept)
    if "/Contents" in container:  # a page, whose stream may have been an array
        container.Contents = pdf.make_stream(data)
    else:  # a form XObject, which is the stream itself
        container.write(data)
    return edited


def _operation(
    operands: list[pikepdf.Object], operator: str
) -> ContentStreamInstruction:
    return ContentStreamInstruction(operands, Operator(operator))


def _objgen(reference: str) -> tuple[int, int]:
    number, generation, _r = reference.split()
    return int(number), int(generation)
