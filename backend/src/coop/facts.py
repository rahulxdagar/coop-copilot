"""What we want to know about a posting. Every answer carries the exact words it came from."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import NamedTuple


class Status(StrEnum):
    FOUND = "found"
    UNCLEAR = "unclear"
    """The posting says something about this, but the rules cannot tell what it means."""
    UNKNOWN = "unknown"
    """The posting says nothing about this, as far as the rules can see."""


class Method(StrEnum):
    RULE = "rule"
    FIELD = "field"
    """The job board gives it in a field of its own, so there are no words to quote."""
    AI = "ai"


@dataclass(frozen=True, slots=True)
class Fact[T]:
    value: T | None = None
    quotes: tuple[str, ...] = ()
    status: Status = Status.UNKNOWN
    method: Method | None = None


def found[T](value: T, *quotes: str, method: Method = Method.RULE) -> Fact[T]:
    return Fact(value, tuple(dict.fromkeys(quotes)), Status.FOUND, method)


def unclear[T](*quotes: str) -> Fact[T]:
    return Fact(None, tuple(dict.fromkeys(quotes)), Status.UNCLEAR)


class Months(NamedTuple):
    """How long the job lasts. No maximum means "or longer"."""

    minimum: int
    maximum: int | None


class YearMonth(NamedTuple):
    year: int
    month: int


class Season(StrEnum):
    WINTER = "winter"
    SPRING = "spring"
    SUMMER = "summer"
    FALL = "fall"


class Start(NamedTuple):
    """A month if the posting names one, otherwise a season."""

    year: int
    month: int | None
    season: Season | None


class Experience(NamedTuple):
    """Years of work experience."""

    minimum: int | None
    maximum: int | None


class Degree(StrEnum):
    BACHELOR = "bachelor"
    MASTER = "master"
    PHD = "phd"
    ANY = "any"
    """A degree is asked for, but no level is named."""


class Education(NamedTuple):
    levels: tuple[Degree, ...]
    enrolled: bool
    """True for "currently pursuing a bachelor's", false for "has a bachelor's"."""


class Graduation(NamedTuple):
    """The graduation dates that are accepted, first and last month included."""

    earliest: YearMonth | None
    latest: YearMonth | None


class WorkAuthorization(StrEnum):
    """From strictest to most open."""

    CITIZEN_OR_RESIDENT = "citizens or permanent residents only"
    SUBSIDY = "paid by a program for citizens and permanent residents"
    EXPORT_CONTROL = "export control rules apply"
    NO_SPONSORSHIP = "no sponsorship"
    MUST_BE_AUTHORIZED = "must be allowed to work in the country"
    SPONSORSHIP = "sponsorship is possible"


@dataclass(frozen=True, slots=True)
class Facts:
    term_length: Fact[Months]
    start: Fact[Start]
    experience: Fact[Experience]
    education: Fact[Education]
    graduation: Fact[Graduation]
    returns_to_school: Fact[bool]
    school: Fact[str]
    work_authorization: Fact[WorkAuthorization]
    deadline: Fact[date]
    starts_now: Fact[bool]
    """Found: "start immediately". Unclear: "an immediate opening", which may leave some time."""
    french: Fact[bool]
    other_language: Fact[str]
    """Such as "Mandarin"."""
    coop_program: Fact[bool]
    """Only for students who are registered in the co-op program of their school."""
    clearance: Fact[bool]
    publications: Fact[bool]
    """Asks for research papers that you have published already."""
    waiting_list: Fact[bool]
    """There is no job yet. The company collects names for later."""
    unread: Fact[bool]
    """The job comes from a list without descriptions, so everything else is from its title."""
