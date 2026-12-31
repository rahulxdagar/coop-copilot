"""Titles and locations here were seen on real boards, unless a comment says otherwise."""

import pytest

from coop.filters import is_in_canada, is_student_job
from coop.models import Posting, Source


def posting(title: str = "", location: str = "", employment_type: str | None = None) -> Posting:
    return Posting(Source.LEVER, "b", "1", "C", title, (location,), "", "", employment_type)


@pytest.mark.parametrize(
    "title",
    [
        "Software Engineer, Intern (Summer)",
        "Research Internship/Co-op",
        "Software Engineering Co-Op",
        "May 2027 Geology Co-op",
        "Stagiaire en développement logiciel - Été 2027",
        "Développeur.se Java - Stage (F/H)",
        "Stage - Project Manager & Automation (F/H) - Paris",
    ],
)
def test_student_titles(title: str) -> None:
    assert is_student_job(posting(title))


@pytest.mark.parametrize(
    "title",
    [
        "Product Designer, Internal Tools",
        "Data Scientist, International",
        "Software Engineer, New Grad",
        "Heavy Duty Mechanic Apprentice",
        "Stage Manager",  # made up
        "Account Executive, Late Stage Startups",  # made up
    ],
)
def test_other_titles(title: str) -> None:
    assert not is_student_job(posting(title))


def test_employment_type_is_enough() -> None:
    assert is_student_job(posting("Research Engineer", employment_type="Intern"))
    assert not is_student_job(posting("Research Engineer", employment_type="FullTime"))


@pytest.mark.parametrize(
    "location",
    [
        "Toronto, ON",
        "Vancouver. BC, Canada",
        "Montréal, Quebec, Canada",
        "Québec, QC",
        "Toronto, CAN",
        "Kanata, CAN",  # made up
        "North York",
        "Oakville",  # made up
        "Ottawa",
        "Calgary Headquarters",
        "Remote (United States | Canada)",
        "Sparwood, BC",
    ],
)
def test_canadian_locations(location: str) -> None:
    assert is_in_canada(posting(location=location))


@pytest.mark.parametrize(
    "location",
    [
        "San Francisco, CA",
        "Ontario, California",  # made up
        "Vancouver, WA",  # made up
        "Vancouver, Washington, United States",  # made up
        "London, United Kingdom",
        "Remote US",
        "",
    ],
)
def test_locations_elsewhere(location: str) -> None:
    assert not is_in_canada(posting(location=location))
