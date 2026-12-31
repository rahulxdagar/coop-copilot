"""Puts everything we know about a job together, ready to show."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from textwrap import shorten

from coop.facts import Facts, Status
from coop.fit import Fit, fit
from coop.fit import Level as FitLevel
from coop.merge import unique
from coop.models import Posting
from coop.profile import (
    Flag,
    Level,
    Profile,
    describe_day,
    describe_months,
    describe_start,
    flags,
    probably_too_early,
)
from coop.rules import extract
from coop.skills import Skill, find_skills
from coop.topics import Topic, topic
from coop.tracking import Tracked

_LONGEST_QUOTE = 220


@dataclass(frozen=True, slots=True)
class Reading:
    """What a posting says, for anybody. Reading takes most of the time, so each posting is read once."""

    posting: Posting
    facts: Facts
    skills: tuple[Skill, ...]
    first_seen: datetime
    also: tuple[str, ...] = ()
    """The keys of the same job in other places."""


@dataclass(frozen=True, slots=True)
class Match:
    """What a posting means for one person."""

    reading: Reading
    flags: tuple[Flag, ...]
    fit: Fit | None = None
    resume: str | None = None
    """The name of the resume to send."""

    @property
    def posting(self) -> Posting:
        return self.reading.posting

    @property
    def facts(self) -> Facts:
        return self.reading.facts

    @property
    def has_conflict(self) -> bool:
        return any(flag.level is Level.CONFLICT for flag in self.flags)

    @property
    def summary(self) -> str:
        """Such as "Toronto, ON | starts May 2027 | 8 months"."""
        start, length = self.facts.start.value, self.facts.term_length.value
        deadline = self.facts.deadline.value
        return " | ".join(
            [
                "; ".join(self.posting.locations),
                f"starts {describe_start(start)}" if start else "start unknown",
                describe_months(length) if length else "length unknown",
                *([f"apply by {describe_day(deadline)}"] if deadline else []),
            ]
        )


def read_all(jobs: Iterable[Tracked]) -> list[Reading]:
    """The software, data and AI jobs, each one once."""
    # The topic is known in no time and leaves out most jobs, so it comes first.
    wanted = [job for job in jobs if is_software(job.posting)]
    return [
        Reading(job.posting, extract(job.posting), find_skills(job.posting), job.first_seen, job.also)
        for job in unique(wanted)
    ]


def match_all(readings: Iterable[Reading], profile: Profile | None, today: date) -> list[Match]:
    """The best first, and the jobs that have a conflict last."""
    matches = []
    mine = frozenset(profile.skills) if profile else frozenset()
    for reading in readings:
        if profile:
            facts = reading.facts
            is_sure = not (facts.unread.value or probably_too_early(facts, profile, today))
            found = fit(reading.skills, mine, is_sure=is_sure)
            resume = dict(profile.resumes).get(found.kind) if found else None
            matches.append(Match(reading, flags(reading.facts, profile, today), found, resume))
        else:
            matches.append(Match(reading, ()))
    matches.sort(key=_order)
    return matches


_FIT_ORDER = {level: number for number, level in enumerate(FitLevel)}


def _order(match: Match) -> tuple[int, int, int, int, str, str]:
    """The same order as in the web app, see filter.ts. The cases for its tests hold both to it."""
    published = match.posting.published_at
    if match.has_conflict:
        group = len(_FIT_ORDER)
    else:
        group = _FIT_ORDER[match.fit.level] if match.fit else int(bool(match.flags))
    return (
        group,
        _start_order(match.facts) if match.fit else 0,
        -match.fit.points if match.fit else 0,
        -published.date().toordinal() if published else 0,
        match.posting.company.casefold(),
        match.posting.title.casefold(),
    )


def _start_order(facts: Facts) -> int:
    """Jobs that name a start come first, and those that want somebody soon come last."""
    if facts.start.value:
        return 0
    return 2 if facts.starts_now.status is not Status.UNKNOWN else 1


def is_software(posting: Posting) -> bool:
    """Titles that do not say, such as "Internship Program", are kept."""
    return topic(posting) is not Topic.OTHER


def short(quote: str) -> str:
    return shorten(quote, width=_LONGEST_QUOTE, placeholder=" ...")
