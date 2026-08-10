"""The vocabulary a detector uses to report concealed content.

No PDF library imports, so a test can build these directly.
"""

from dataclasses import dataclass
from enum import Enum


class VectorClass(Enum):
    """Attack surface classes, catalogued in docs/attack-surface.md."""

    PAINTED_INVISIBLE = "A"
    OUTSIDE_CONTENT_STREAM = "B"
    REMAPPED_GLYPHS = "C"
    UNICODE = "D"
    FULLY_VISIBLE = "E"
    IMAGE_ONLY = "F"


class Confidence(Enum):
    """CONFIRMED is an observable property of the file. SUSPECTED rests on
    inference, and the report words it as a suspicion."""

    CONFIRMED = "confirmed"
    SUSPECTED = "suspected"


@dataclass(frozen=True)
class Location:
    """Where the payload sits, precisely enough to remove it.

    `obj` is the stream that holds it, which is the page for ordinary text and
    the form XObject when the text lives inside one. Page is None for document
    level objects such as the information dictionary, which belong to no page.
    """

    obj: str
    page: int | None = None
    instruction: int | None = None  # position in that stream's operator list
    # The entry to unset, when the text is not in a stream. A path such as
    # "/Names/EmbeddedFiles" reaches an entry inside a dictionary that has no
    # object number of its own and so cannot be addressed directly.
    key: str | None = None

    def __post_init__(self) -> None:
        if not self.obj:
            raise ValueError("Location needs an object reference")
        if self.page is not None and self.page < 1:
            raise ValueError(f"pages are 1-based, got {self.page}")


@dataclass(frozen=True)
class Finding:
    """Text concealed from the reader but reachable by an extractor.

    Confidence has no default. An unlabelled finding cannot be worded correctly
    in the report, and guessing the label is how a suspicion becomes a claim.

    `rule` is the stable name of what found this; `mechanism` is the sentence the
    report prints. Policy matches on the first, so a reworded report cannot
    silently change what gets removed.
    """

    vector: VectorClass
    confidence: Confidence
    rule: str
    mechanism: str
    payload: str
    location: Location
    # The codes that should stand in place of the ones found, when the fix is a
    # rewrite rather than a deletion. Only the detector knows the encoding, so
    # only the detector can work this out; the policy still decides whether to
    # apply it.
    replacement: bytes | None = None

    def __post_init__(self) -> None:
        if not self.rule:
            raise ValueError("Finding needs the name of the rule that found it")
        if not self.mechanism:
            raise ValueError("Finding needs the mechanism that concealed it")
        if not self.payload:
            raise ValueError("Finding needs the text that would reach the model")
