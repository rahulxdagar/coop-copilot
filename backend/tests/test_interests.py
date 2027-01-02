"""The names and places are from real postings seen in January 2027, if nothing else is said."""

import pytest

from coop.interests import is_energy, is_near_home
from coop.models import Posting, Source


@pytest.mark.parametrize(
    "company",
    [
        "Shell",
        "Chevron",
        "suncor",
        "Enbridge",
        "Cenovus Energy",
        "TC Energy",
        "Trans Mountain Corporation",
        "hydroottawa",
        "Hydro Ottawa",
        "brucepower",
        "Ontario Power Generation",
        "gibsonenergy",
        "LNG Canada",
        "Imperial Oil",
        "ARC Resources",
        "Wolf Midstream",
        "Capital Power",
    ],
)
def test_energy_companies(company: str) -> None:
    assert is_energy(company)


@pytest.mark.parametrize(
    "company",
    ["Imperial College London", "Shellworks", "BPM Software", "PowerSchool", "Planswell", "RBC", "SOTI"],
)
def test_names_that_only_look_like_energy(company: str) -> None:  # made up
    assert not is_energy(company)


@pytest.mark.parametrize(
    ("places", "expected"),
    [
        (("Ottawa, ON, Canada",), True),
        (("Toronto, ON, Canada", "Kanata, Ontario, Canada"), True),
        (("Gatineau, Quebec, Canada",), True),
        (("Chalk River, Ontario, Canada",), True),
        (("Orléans, ON",), True),
        (("New Orleans, Louisiana",), False),
        (("Ottawa, Illinois, United States",), False),
        (("Toronto, Ontario, Canada",), False),
        ((), False),
    ],
)
def test_near_home(places: tuple[str, ...], expected: bool) -> None:
    posting = Posting(Source.LEVER, "x", "1", "Example", "Software Intern", places, "", "")
    assert is_near_home(posting) is expected
