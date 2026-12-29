from datetime import date

import pytest

from coop.facts import Degree, Months, YearMonth
from coop.models import Posting, Source
from coop.profile import Level, Profile, flags
from coop.rules import extract
from coop.topics import Topic, topic

ME = Profile(
    degree=Degree.MASTER,
    graduation=YearMonth(2028, 4),
    school="University of Example",
    years_of_experience=4,
    wanted_months=Months(4, 12),
    citizen_or_permanent_resident=False,
)
TODAY = date(2026, 12, 29)


def posting(text: str, title: str = "Intern") -> Posting:
    return Posting(Source.LEVER, "b", "1", "C", title, (), "", text)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("Maximum 3 years of experience", "Asks for at most 3 years of experience, you have 4"),
        ("At least 5 years of experience", "Asks for at least 5 years of experience, you have 4"),
        ("Currently pursuing a PhD", "Asks for PhD students, you are a master's student"),
        (
            "Currently pursuing a Bachelor's degree",
            "Asks for bachelor's students, you are a master's student",
        ),
        ("PhD degree in Physics", "Asks for a PhD degree"),
        (
            "graduating between May 2027 and December 2027",
            "Wants graduation between May 2027 and December 2027, yours is April 2028",
        ),
        ("Duration: 2 months", "Lasts 2 months, you want 4 to 12 months"),
        ("Duration: 16 months or more", "Lasts 16 months or longer, you want 4 to 12 months"),
        ("Starting in September 2026", "Started already (September 2026)"),
        ("Applications close: 16 December 2026", "The deadline was December 16, 2026"),
        (
            "This job is only open to students of Waterloo University",
            "Only for students of Waterloo University",
        ),
        ("Must be a Canadian citizen or permanent resident", "Only for citizens or permanent residents"),
        (
            "Duration: 12 months\nStarting in May 2027\nMust return to school after the internship",
            "You must return to school after it, but it ends in May 2028 or later",
        ),
    ],
)
def test_conflict(text: str, message: str) -> None:
    [flag] = flags(extract(posting(text)), ME, TODAY)
    assert (flag.level, flag.message) == (Level.CONFLICT, message)
    assert all(quote in text for quote in flag.quotes)
    assert flag.quotes


@pytest.mark.parametrize(
    "text",
    [
        "Up to 4 years of experience",
        "Currently pursuing a Bachelor's or Master's degree",
        "Currently pursuing a degree in Computer Science",
        "Bachelor's degree in Computer Science",
        "graduating in December 2027 or later",
        "Duration: 12 months or more",
        "Starting in December 2026",
        "Apply by December 29, 2026",
        "This job is only open to students of Example University",
        "Must be legally authorized to work in Canada",
        "Duration: 8 months\nStarting in May 2027\nMust return to school after the internship",
        "",
    ],
)
def test_no_conflict(text: str) -> None:
    assert flags(extract(posting(text)), ME, TODAY) == ()


def test_no_sponsorship_is_something_to_check() -> None:
    [flag] = flags(extract(posting("This position does not provide work permit sponsorship.")), ME, TODAY)
    assert flag.level is Level.CHECK


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Software Engineer, Intern (Summer)", Topic.SOFTWARE),
        ("AI/ML Engineer Intern (2027)", Topic.SOFTWARE),
        ("Stagiaire en développement logiciel - Été 2027", Topic.SOFTWARE),
        ("Business Development Intern", Topic.OTHER),
        ("Sales Engineering Co-Op", Topic.OTHER),
        ("Mechanical Analysis Intern (May 2027) (12 months)", Topic.OTHER),
        ("Internship Program", Topic.UNSURE),
        ("Make it count: Finance Intern", Topic.OTHER),  # made up: "it" is not IT
    ],
)
def test_topic(title: str, expected: Topic) -> None:
    assert topic(posting("", title)) is expected
