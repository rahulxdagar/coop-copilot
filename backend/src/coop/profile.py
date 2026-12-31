"""One person's situation, and what in a posting speaks against it.

A flag never hides a job. It shows the words, and the person decides.
"""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from coop.dates import SEASON_MONTHS
from coop.facts import (
    Degree,
    Education,
    Experience,
    Facts,
    Graduation,
    Months,
    Start,
    WorkAuthorization,
    YearMonth,
)


class Level(StrEnum):
    CONFLICT = "conflict"
    """Taken word for word, the posting rules this person out."""
    CHECK = "check"
    """It depends on details that the posting or the profile does not give."""


@dataclass(frozen=True, slots=True)
class Flag:
    level: Level
    message: str
    quotes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Profile:
    degree: Degree
    graduation: YearMonth
    school: str
    years_of_experience: int
    wanted_months: Months
    citizen_or_permanent_resident: bool


def load_profile(text: str) -> Profile:
    data = json.loads(text)
    year, month = data["graduation"].split("-")
    shortest, longest = data["wanted_months"]
    return Profile(
        degree=Degree(data["degree"]),
        graduation=YearMonth(int(year), int(month)),
        school=data["school"],
        years_of_experience=data["years_of_experience"],
        wanted_months=Months(shortest, longest),
        citizen_or_permanent_resident=data["citizen_or_permanent_resident"],
    )


def profile_from_json(data: Any) -> Profile:
    """Reads the form that the web app uses. It comes from a browser, so everything in it is checked."""

    def number(value: object, least: int, most: int, name: str) -> int:
        if type(value) is not int or not least <= value <= most:
            raise ValueError(f"{name} is not a number from {least} to {most}")
        return value

    def part(value: object, name: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError(f"{name} is missing")
        return value

    data = part(data, "it")
    if data.get("degree") not in ("bachelor", "master", "phd"):
        raise ValueError("degree is unknown")
    if not isinstance(school := data.get("school"), str) or len(school) > 200:
        raise ValueError("school is not a short text")
    if not isinstance(resident := data.get("citizen_or_permanent_resident"), bool):
        raise ValueError("citizen_or_permanent_resident is not true or false")
    graduation, months = part(data.get("graduation"), "graduation"), part(data.get("wanted_months"), "months")
    shortest = number(months.get("minimum"), 1, 60, "the shortest term")
    return Profile(
        degree=Degree(data["degree"]),
        graduation=YearMonth(
            number(graduation.get("year"), 2000, 2100, "the year"),
            number(graduation.get("month"), 1, 12, "the month"),
        ),
        school=school,
        years_of_experience=number(data.get("years_of_experience"), 0, 80, "experience"),
        wanted_months=Months(shortest, number(months.get("maximum"), shortest, 60, "the longest term")),
        citizen_or_permanent_resident=resident,
    )


def flags(facts: Facts, me: Profile, today: date) -> tuple[Flag, ...]:
    return tuple(_flags(facts, me, today))


def _flags(facts: Facts, me: Profile, today: date) -> Iterator[Flag]:
    def conflict(message: str, quotes: tuple[str, ...]) -> Flag:
        return Flag(Level.CONFLICT, message, quotes)

    if (deadline := facts.deadline).value and deadline.value < today:
        yield conflict(f"The deadline was {describe_day(deadline.value)}", deadline.quotes)

    if (school := facts.school).value and _school_words(school.value) != _school_words(me.school):
        yield conflict(f"Only for students of {school.value}", school.quotes)

    if (education := facts.education).value and (problem := _education_problem(education.value, me)):
        yield conflict(problem, education.quotes)

    if (experience := facts.experience).value and (problem := _experience_problem(experience.value, me)):
        yield conflict(problem, experience.quotes)

    if (graduation := facts.graduation).value and not _accepts(graduation.value, me.graduation):
        wanted = describe_graduation(graduation.value)
        yield conflict(f"Wants graduation {wanted}, yours is {_month(me.graduation)}", graduation.quotes)

    if (length := facts.term_length).value and not _overlap(length.value, me.wanted_months):
        wanted = describe_months(me.wanted_months)
        yield conflict(f"Lasts {describe_months(length.value)}, you want {wanted}", length.quotes)

    if facts.start.value:
        first, last = _start_range(facts.start.value)
        if last < YearMonth(today.year, today.month):
            yield conflict(f"Started already ({describe_start(facts.start.value)})", facts.start.quotes)
        elif facts.returns_to_school.value and facts.term_length.value:
            end = _add_months(first, facts.term_length.value.minimum)
            if end >= me.graduation:
                yield conflict(
                    f"You must return to school after it, but it ends in {_month(end)} or later",
                    facts.returns_to_school.quotes,
                )

    if not me.citizen_or_permanent_resident:
        permission = facts.work_authorization
        if permission.value is WorkAuthorization.CITIZEN_OR_RESIDENT:
            yield conflict("Only for citizens or permanent residents", permission.quotes)
        elif permission.value is WorkAuthorization.EXPORT_CONTROL:
            yield Flag(Level.CHECK, "Export rules can exclude some nationalities", permission.quotes)
        elif permission.value is WorkAuthorization.NO_SPONSORSHIP:
            message = "No sponsorship, so your own work permit must cover this job"
            yield Flag(Level.CHECK, message, permission.quotes)


_RANK = {Degree.BACHELOR: 1, Degree.MASTER: 2, Degree.PHD: 3}
_STUDENT = {Degree.BACHELOR: "bachelor's", Degree.MASTER: "master's", Degree.PHD: "PhD"}


def _education_problem(asked: Education, me: Profile) -> str | None:
    if Degree.ANY in asked.levels or me.degree in asked.levels:
        return None
    names = " or ".join(_STUDENT[level] for level in asked.levels)
    if asked.enrolled:
        return f"Asks for {names} students, you are a {_STUDENT[me.degree]} student"
    if min(_RANK[level] for level in asked.levels) > _RANK[me.degree]:
        return f"Asks for a {names} degree"
    return None


def _experience_problem(asked: Experience, me: Profile) -> str | None:
    if asked.maximum is not None and me.years_of_experience > asked.maximum:
        return f"Asks for at most {_years(asked.maximum)} of experience, you have {me.years_of_experience}"
    if asked.minimum is not None and me.years_of_experience < asked.minimum:
        return f"Asks for at least {_years(asked.minimum)} of experience, you have {me.years_of_experience}"
    return None


def _accepts(window: Graduation, mine: YearMonth) -> bool:
    return (window.earliest is None or window.earliest <= mine) and (
        window.latest is None or mine <= window.latest
    )


def _overlap(a: Months, b: Months) -> bool:
    return (b.maximum is None or a.minimum <= b.maximum) and (a.maximum is None or b.minimum <= a.maximum)


def _school_words(name: str) -> set[str]:
    return set(re.findall(r"\w+", name.casefold())) - {"university", "of", "the"}


def _start_range(start: Start) -> tuple[YearMonth, YearMonth]:
    if start.month:
        return YearMonth(start.year, start.month), YearMonth(start.year, start.month)
    # A winter term can start in December, but then it is named after the next year.
    months = SEASON_MONTHS[start.season] - {12} if start.season else {1, 12}
    return YearMonth(start.year, min(months)), YearMonth(start.year, max(months))


def _add_months(start: YearMonth, months: int) -> YearMonth:
    years, month = divmod(start.month - 1 + months, 12)
    return YearMonth(start.year + years, month + 1)


def _month(value: YearMonth) -> str:
    return date(value.year, value.month, 1).strftime("%B %Y")


def _years(count: int) -> str:
    return f"{count} year" if count == 1 else f"{count} years"


def describe_day(value: date) -> str:
    return f"{value:%B} {value.day}, {value.year}"


def describe_months(value: Months) -> str:
    if value.maximum is None:
        return f"{value.minimum} months or longer"
    if value.minimum == value.maximum:
        return f"{value.minimum} month" if value.minimum == 1 else f"{value.minimum} months"
    return f"{value.minimum} to {value.maximum} months"


def describe_start(value: Start) -> str:
    if value.month:
        return _month(YearMonth(value.year, value.month))
    return f"{value.season or ''} {value.year}".strip()


def describe_graduation(value: Graduation) -> str:
    if value.earliest and value.latest:
        return f"between {_month(value.earliest)} and {_month(value.latest)}"
    if value.earliest:
        return f"in {_month(value.earliest)} or later"
    return f"by {_month(value.latest)}" if value.latest else ""
