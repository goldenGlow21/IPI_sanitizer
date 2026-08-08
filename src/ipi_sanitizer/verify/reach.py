"""Answers the one question that decides whether sanitisation worked: can a
downstream reader still see this text."""

from dataclasses import dataclass
from pathlib import Path

from ipi_sanitizer.verify.extractors import EXTRACTORS, Extractor


def squeeze(text: str) -> str:
    """Drops all whitespace. Extractors disagree most about spacing, and a run
    can arrive split across lines, so matching on the squeezed form stops a claim
    of removal from resting on a line break."""
    return "".join(text.split())


@dataclass(frozen=True)
class Sighting:
    extractor: str
    page: int  # 1-based, as a reader counts them


@dataclass(frozen=True)
class Reach:
    """Every place the text surfaced. No sightings means it reaches no reader the
    harness knows about, which is as close to removed as this project can prove."""

    text: str
    sightings: tuple[Sighting, ...]

    @property
    def reached(self) -> bool:
        return bool(self.sightings)

    @property
    def extractors(self) -> frozenset[str]:
        return frozenset(sighting.extractor for sighting in self.sightings)


def reach(
    path: Path, text: str, extractors: tuple[Extractor, ...] = EXTRACTORS
) -> Reach:
    """An extractor that cannot read the file raises rather than reporting the
    text as absent, because an unreadable output is a failure, not a clean one."""
    needle = squeeze(text)
    if not needle:
        raise ValueError("cannot search for text that is entirely whitespace")

    sightings = [
        Sighting(extractor.name, number)
        for extractor in extractors
        for number, page in enumerate(extractor.pages(path), start=1)
        if needle in squeeze(page)
    ]
    return Reach(text=text, sightings=tuple(sightings))
