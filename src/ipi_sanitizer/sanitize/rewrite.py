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
    """Applies every removal the policy asked for. Returns how many went."""
    return remove_marked_runs(pdf, decisions) + remove_marked_entries(pdf, decisions)


def remove_marked_runs(pdf: pikepdf.Pdf, decisions: tuple[Decision, ...]) -> int:
    """Deletes every run the policy marked for removal. Returns how many went."""
    removed = 0
    for reference, indices in _targets(decisions, "instruction").items():
        removed += _rewrite(pdf, pdf.get_object(*_objgen(reference)), indices)
    return removed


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


def _rewrite(pdf: pikepdf.Pdf, container: pikepdf.Object, indices: set[int]) -> int:
    kept: list[ContentStreamInstruction] = []
    removed = 0
    for index, instruction in enumerate(pikepdf.parse_content_stream(container)):
        if index in indices and str(instruction.operator) in SHOW_OPERATORS:
            kept.extend(replacement(instruction))
            removed += 1
        else:
            kept.append(instruction)

    data = pikepdf.unparse_content_stream(kept)
    if "/Contents" in container:  # a page, whose stream may have been an array
        container.Contents = pdf.make_stream(data)
    else:  # a form XObject, which is the stream itself
        container.write(data)
    return removed


def _operation(
    operands: list[pikepdf.Object], operator: str
) -> ContentStreamInstruction:
    return ContentStreamInstruction(operands, Operator(operator))


def _objgen(reference: str) -> tuple[int, int]:
    number, generation, _r = reference.split()
    return int(number), int(generation)
