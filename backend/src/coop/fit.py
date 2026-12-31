"""How well a job fits a person, by the skills that the posting names.

The points are simple on purpose, so that the app can explain them. They were chosen on one half of 466 jobs
that were judged before, and tested on the other half, see docs/fit.md. The web app has the same rules in
fit.ts.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from enum import StrEnum

from coop.skills import Kind, Skill

HAVE = 2
MISSING = -1
MISSING_CORE = -4
"""For the core of another job, such as chip design."""
IN_TITLE = 3
"""The title says what the job is about, so its skills count three times."""

STRONG = 12
GOOD = 2


class Level(StrEnum):
    STRONG = "strong"
    GOOD = "good"
    LONG_SHOT = "long shot"


@dataclass(frozen=True, slots=True)
class Fit:
    level: Level
    points: int
    kind: Kind
    """What most of the job is about: software, data or AI."""
    have: tuple[str, ...]
    missing: tuple[str, ...]


def fit(skills: Sequence[Skill], mine: Collection[str], *, is_sure: bool = True) -> Fit | None:
    """None for somebody who did not say what they can do.

    A job is not a strong fit if only its title could be read, or if it probably starts too early.
    """
    if not mine:
        return None
    points = sum(_points(skill, skill.name in mine) for skill in skills)
    level = Level.STRONG if points >= STRONG else Level.GOOD if points >= GOOD else Level.LONG_SHOT
    if level is Level.STRONG and not is_sure:
        level = Level.GOOD
    return Fit(
        level,
        points,
        main_kind(skills),
        tuple(skill.name for skill in skills if skill.name in mine),
        tuple(skill.name for skill in skills if skill.name not in mine),
    )


def _points(skill: Skill, is_mine: bool) -> int:
    points = HAVE if is_mine else MISSING_CORE if skill.kind is Kind.OTHER else MISSING
    return points * (IN_TITLE if skill.in_title else 1)


def main_kind(skills: Sequence[Skill]) -> Kind:
    """Software, if nothing points to data or AI more."""

    def weight(*kinds: Kind) -> int:
        return sum(IN_TITLE if skill.in_title else 1 for skill in skills if skill.kind in kinds)

    if weight(Kind.SOFTWARE) >= weight(Kind.DATA, Kind.AI):
        return Kind.SOFTWARE
    return Kind.DATA if weight(Kind.DATA) >= weight(Kind.AI) else Kind.AI
