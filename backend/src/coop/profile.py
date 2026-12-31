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
    Fact,
    Facts,
    Graduation,
    Months,
    Season,
    Start,
    Status,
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
    # Profiles that were saved before these three existed do not have them.
    available_from: YearMonth | None = None
    """None means right away."""
    speaks_french: bool = False
    """Well enough to work in it. A beginner answers no."""
    in_coop_program: bool = True
    skills: tuple[str, ...] = ()
    """Names from skills.py. Without them, jobs are not ranked by how well they fit."""
    resumes: tuple[tuple[str, str], ...] = ()
    """Which resume to send for each kind of job, such as ("data", "AI")."""


MOST_SKILLS = 300
LONGEST_NAME = 60


def load_profile(text: str) -> Profile:
    data = json.loads(text)

    def month(text: str) -> YearMonth:
        year, number = text.split("-")
        return YearMonth(int(year), int(number))

    shortest, longest = data["wanted_months"]
    return Profile(
        degree=Degree(data["degree"]),
        graduation=month(data["graduation"]),
        school=data["school"],
        years_of_experience=data["years_of_experience"],
        wanted_months=Months(shortest, longest),
        citizen_or_permanent_resident=data["citizen_or_permanent_resident"],
        available_from=month(data["available_from"]) if data.get("available_from") else None,
        speaks_french=data.get("speaks_french", False),
        in_coop_program=data.get("in_coop_program", True),
        skills=tuple(data.get("skills", ())),
        resumes=tuple(data.get("resumes", {}).items()),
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

    def answer(value: object, name: str) -> bool:
        if not isinstance(value, bool):
            raise ValueError(f"{name} is not true or false")
        return value

    def month(value: object, name: str) -> YearMonth:
        date = part(value, name)
        return YearMonth(
            number(date.get("year"), 2000, 2100, "the year"), number(date.get("month"), 1, 12, "the month")
        )

    def name(value: object) -> str:
        if not isinstance(value, str) or not 0 < len(value) <= LONGEST_NAME:
            raise ValueError("a skill or resume is not a short text")
        return value

    data = part(data, "it")
    if data.get("degree") not in ("bachelor", "master", "phd"):
        raise ValueError("degree is unknown")
    if not isinstance(school := data.get("school"), str) or len(school) > 200:
        raise ValueError("school is not a short text")
    months = part(data.get("wanted_months"), "months")
    resident = data.get("citizen_or_permanent_resident")
    ready = data.get("available_from")
    skills = data.get("skills", [])
    if not isinstance(skills, list) or len(skills) > MOST_SKILLS:
        raise ValueError("skills is not a short list")
    resumes = part(data.get("resumes", {}), "resumes")
    if not resumes.keys() <= {"software", "data", "ai"}:
        raise ValueError("resumes has an unknown kind of job")
    shortest = number(months.get("minimum"), 1, 60, "the shortest term")
    return Profile(
        degree=Degree(data["degree"]),
        graduation=month(data.get("graduation"), "graduation"),
        school=school,
        years_of_experience=number(data.get("years_of_experience"), 0, 80, "experience"),
        wanted_months=Months(shortest, number(months.get("maximum"), shortest, 60, "the longest term")),
        citizen_or_permanent_resident=answer(resident, "citizen_or_permanent_resident"),
        available_from=None if ready is None else month(ready, "available_from"),
        speaks_french=answer(data.get("speaks_french", False), "speaks_french"),
        in_coop_program=answer(data.get("in_coop_program", True), "in_coop_program"),
        skills=tuple(name(skill) for skill in skills),
        resumes=tuple((kind, name(resume)) for kind, resume in resumes.items()),
    )


def flags(facts: Facts, me: Profile, today: date) -> tuple[Flag, ...]:
    return tuple(_flags(facts, me, today))


def _flags(facts: Facts, me: Profile, today: date) -> Iterator[Flag]:
    if facts.unread.value:
        yield _check("Only the title was read, so open the posting", facts.unread)

    if (deadline := facts.deadline).value and deadline.value < today:
        yield _conflict(f"The deadline was {describe_day(deadline.value)}", deadline)
    elif deadline.status is Status.UNCLEAR:
        yield _check("The deadline is not clear", deadline)

    if (school := facts.school).value and _school_words(school.value) != _school_words(me.school):
        yield _conflict(f"Only for students of {school.value}", school)

    if (education := facts.education).value and (problem := _education_problem(education.value, me)):
        yield _conflict(problem, education)
    elif education.status is Status.UNCLEAR:
        yield _check("Says something about degrees that this app cannot judge", education)

    if (experience := facts.experience).value and (problem := _experience_problem(experience.value, me)):
        yield _conflict(problem, experience)
    elif (
        experience.value and (most := experience.value.maximum) is not None and most < me.years_of_experience
    ):
        # "1 to 2 years" says what is enough, and seldom shuts the door for more.
        wanted = f"{experience.value.minimum} to {_years(most)}"
        yield _check(f"Asks for {wanted} of experience, you have {me.years_of_experience}", experience)
    elif experience.status is Status.UNCLEAR:
        yield _check("Asks for experience that this app cannot compare with yours", experience)

    if (graduation := facts.graduation).value and not _accepts(graduation.value, me.graduation):
        wanted = describe_graduation(graduation.value)
        yield _conflict(f"Wants graduation {wanted}, yours is {_month(me.graduation)}", graduation)
    elif graduation.status is Status.UNCLEAR:
        yield _check("Only for students in a certain year, so compare it with yours", graduation)

    if (length := facts.term_length).value and not _overlap(length.value, me.wanted_months):
        message = f"Lasts {describe_months(length.value)}, you want {describe_months(me.wanted_months)}"
        if length.value.maximum == me.wanted_months.minimum - 1:
            # Many summer internships last 12 weeks, and some schools count that as a term of 4 months.
            yield _check(f"{message}. Ask if your school accepts it", length)
        else:
            yield _conflict(message, length)
    elif length.status is Status.UNCLEAR:
        yield _check("The length is not clear", length)

    yield from _start_flags(facts, me, YearMonth(today.year, today.month))

    if not me.speaks_french:
        if facts.french.value:
            yield _conflict("Asks for French", facts.french)
        elif facts.french.status is Status.UNCLEAR:
            yield _check("You may need French", facts.french)

    if facts.other_language.value:
        yield _check(f"Asks for {facts.other_language.value}", facts.other_language)

    if facts.coop_program.value and not me.in_coop_program:
        yield _conflict("Only for students in a co-op program", facts.coop_program)
    if facts.publications.value:
        yield _check("Asks for research papers that you have published", facts.publications)
    if facts.waiting_list.value:
        yield _check("There is no job yet, only a list for later", facts.waiting_list)

    if not me.citizen_or_permanent_resident:
        yield from _permit_flags(facts)


def probably_too_early(facts: Facts, me: Profile, today: date) -> bool:
    """They want somebody soon, and do not say when."""
    return (
        facts.start.status is Status.UNKNOWN
        and facts.starts_now.status is Status.UNCLEAR
        and _ready(me, YearMonth(today.year, today.month)) is not None
    )


def _ready(me: Profile, this_month: YearMonth) -> YearMonth | None:
    """From when you can start, if that is not now."""
    return me.available_from if me.available_from and me.available_from > this_month else None


def _start_flags(facts: Facts, me: Profile, this_month: YearMonth) -> Iterator[Flag]:
    start = facts.start
    ready = _ready(me, this_month)
    if start.value:
        first, last = _start_range(start.value)
        if last < this_month:
            yield _conflict(f"Started already ({describe_start(start.value)})", start)
            return
        if ready and last < ready:
            yield _conflict(
                f"Starts in {describe_start(start.value)}, you can start in {_month(ready)}", start
            )
        elif ready and first < ready and start.value.season is Season.SPRING:
            yield _check(f"Spring can mean January, and you can start in {_month(ready)}", start)
        if facts.returns_to_school.value and facts.term_length.value:
            end = _add_months(first, facts.term_length.value.minimum)
            if end >= me.graduation:
                message = f"You must return to school after it, but it ends in {_month(end)} or later"
                yield _conflict(message, facts.returns_to_school)
    elif start.status is Status.UNCLEAR:
        yield _check("The start is not clear", start)
    elif ready and facts.starts_now.value:
        yield _conflict(f"Starts right away, you can start in {_month(ready)}", facts.starts_now)
    elif ready and facts.starts_now.status is Status.UNCLEAR:
        yield _check(f"They want somebody soon, you can start in {_month(ready)}", facts.starts_now)


def _permit_flags(facts: Facts) -> Iterator[Flag]:
    """For everybody who is not a citizen or permanent resident."""
    permission = facts.work_authorization
    if permission.value is WorkAuthorization.CITIZEN_OR_RESIDENT:
        yield _conflict("Only for citizens or permanent residents", permission)
    elif permission.value is WorkAuthorization.SUBSIDY:
        yield _conflict("Paid by a program for citizens and permanent residents", permission)
    elif permission.value is WorkAuthorization.EXPORT_CONTROL:
        yield _check("Export rules can exclude some nationalities", permission)
    elif permission.value is WorkAuthorization.NO_SPONSORSHIP:
        yield _check("No sponsorship, so your own work permit must cover this job", permission)
    elif permission.status is Status.UNCLEAR:
        yield _check("Says something about citizenship that this app cannot judge", permission)
    if facts.clearance.value:
        yield _check("Needs a security clearance, so ask if your status allows it", facts.clearance)


def _conflict(message: str, fact: Fact[Any]) -> Flag:
    return Flag(Level.CONFLICT, message, fact.quotes)


def _check(message: str, fact: Fact[Any]) -> Flag:
    return Flag(Level.CHECK, message, fact.quotes)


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
    if asked.minimum is None and asked.maximum is not None and me.years_of_experience > asked.maximum:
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
