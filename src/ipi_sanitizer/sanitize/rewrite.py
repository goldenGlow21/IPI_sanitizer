"""Takes the marked text out of a document's content streams.

Only the operator that shows the glyphs is touched. The graphics state around it
is left alone, so nothing that follows shifts, and the edit is the smallest one
that removes the text.
"""

from collections import defaultdict

import pikepdf
from pikepdf import ContentStreamInstruction, Operator

from ipi_sanitizer.policy import Action, Decision

SHOW_OPERATORS = frozenset({"Tj", "TJ", "'", '"'})


def remove_marked_runs(pdf: pikepdf.Pdf, decisions: tuple[Decision, ...]) -> int:
    """Deletes every run the policy marked for removal. Returns how many went."""
    removed = 0
    for reference, indices in _targets(decisions).items():
        removed += _rewrite(pdf, pdf.get_object(*_objgen(reference)), indices)
    return removed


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


def _targets(decisions: tuple[Decision, ...]) -> dict[str, set[int]]:
    targets: dict[str, set[int]] = defaultdict(set)
    for decision in decisions:
        location = decision.finding.location
        if decision.action is Action.REMOVE and location.instruction is not None:
            targets[location.obj].add(location.instruction)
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
