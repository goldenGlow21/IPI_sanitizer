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
    """Applies every edit the policy asked for. Returns how many were made.

    Where a finding sits decides how it goes: an instruction alone means a text
    operator, a key alone means a dictionary entry, and both together mean a key
    inside a dictionary written out in the middle of a content stream.
    """
    return remove_marked_runs(pdf, decisions) + remove_marked_entries(pdf, decisions)


def remove_marked_runs(pdf: pikepdf.Pdf, decisions: tuple[Decision, ...]) -> int:
    """Every edit inside a content stream, in one pass per stream.

    Dropping a text operator changes how many instructions there are, so a second
    pass would be counting different positions from the ones the detector saw.
    """
    drops = _by_container(decisions, Action.REMOVE)
    repairs = _by_container(decisions, Action.REWRITE)
    strips = _inline_keys(decisions)

    edited = 0
    for reference in set(drops) | set(repairs) | set(strips):
        edited += _edit(
            pdf,
            pdf.get_object(*_objgen(reference)),
            drops=drops.get(reference, {}),
            repairs=repairs.get(reference, {}),
            strips=strips.get(reference, {}),
        )
    return edited


def remove_marked_entries(pdf: pikepdf.Pdf, decisions: tuple[Decision, ...]) -> int:
    """Unsets the dictionary entries the policy marked. An entry two rules both
    name is only counted once, because the file only loses it once."""
    removed = 0
    for reference, keys in _entry_keys(decisions).items():
        container = pdf.get_object(*_objgen(reference))
        removed += sum(_unset(container, key) for key in sorted(keys))
    return removed


def stripped(
    instruction: ContentStreamInstruction, key: str
) -> ContentStreamInstruction:
    """The same marked content operator without one entry of its dictionary."""
    tag, properties = instruction.operands
    trimmed = pikepdf.Dictionary(
        {name: value for name, value in properties.items() if name != key}
    )
    return _operation([tag, trimmed], str(instruction.operator))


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


def _entry_keys(decisions: tuple[Decision, ...]) -> dict[str, set[str]]:
    """Keys on an object that has its own number, so it can be reached directly."""
    targets: dict[str, set[str]] = defaultdict(set)
    for decision in _marked(decisions, Action.REMOVE):
        where = decision.finding.location
        if where.key is not None and where.instruction is None:
            targets[where.obj].add(where.key)
    return targets


def _inline_keys(decisions: tuple[Decision, ...]) -> dict[str, dict[int, str]]:
    """Keys in a dictionary that only exists as an operand, which has no number
    of its own and so is reached through the instruction that carries it."""
    targets: dict[str, dict[int, str]] = defaultdict(dict)
    for decision in _marked(decisions, Action.REMOVE):
        where = decision.finding.location
        if where.key is not None and where.instruction is not None:
            targets[where.obj][where.instruction] = where.key
    return targets


def _marked(decisions: tuple[Decision, ...], action: Action) -> list[Decision]:
    return [decision for decision in decisions if decision.action is action]


def _by_container(
    decisions: tuple[Decision, ...], action: Action
) -> dict[str, dict[int, bytes | None]]:
    """Instruction index to replacement, grouped by the stream that holds it."""
    grouped: dict[str, dict[int, bytes | None]] = defaultdict(dict)
    for decision in _marked(decisions, action):
        location = decision.finding.location
        if location.instruction is not None and location.key is None:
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
    strips: dict[int, str],
) -> int:
    kept: list[ContentStreamInstruction] = []
    edited = 0
    for index, instruction in enumerate(pikepdf.parse_content_stream(container)):
        if index in strips and len(instruction.operands) == 2:
            kept.append(stripped(instruction, strips[index]))
            edited += 1
        elif str(instruction.operator) not in SHOW_OPERATORS:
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
