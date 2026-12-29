"""Puts everything we know about a job together, ready to show."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from textwrap import shorten

from coop.facts import Facts, Status
from coop.models import Posting
from coop.profile import Flag, Level, Profile, describe_day, describe_months, describe_start, flags
from coop.rules import extract
from coop.topics import Topic, topic

_LONGEST_QUOTE = 220


@dataclass(frozen=True, slots=True)
class Match:
    posting: Posting
    facts: Facts
    flags: tuple[Flag, ...]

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

    @property
    def unclear(self) -> tuple[tuple[str, tuple[str, ...]], ...]:
        facts = (
            ("start", self.facts.start),
            ("length", self.facts.term_length),
            ("deadline", self.facts.deadline),
        )
        return tuple((name, fact.quotes) for name, fact in facts if fact.status is Status.UNCLEAR)


def match_all(postings: Iterable[Posting], profile: Profile | None, today: date) -> list[Match]:
    """Sorted by company, with the jobs that have a conflict last."""
    matches = []
    for posting in postings:
        facts = extract(posting)
        matches.append(Match(posting, facts, flags(facts, profile, today) if profile else ()))
    matches.sort(key=lambda m: (m.has_conflict, m.posting.company.casefold(), m.posting.title))
    return matches


def is_software(posting: Posting) -> bool:
    """Titles that do not say, such as "Internship Program", are kept."""
    return topic(posting) is not Topic.OTHER


def short(quote: str) -> str:
    return shorten(quote, width=_LONGEST_QUOTE, placeholder=" ...")
