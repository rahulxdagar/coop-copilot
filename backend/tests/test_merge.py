"""The names, titles and links are from real postings seen in December 2026. The texts are made up."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from coop.merge import company_key, find_again, unique
from coop.models import Posting, Source
from coop.tracking import Tracked

NOW = datetime(2026, 12, 31, tzinfo=UTC)
LONG = "Join a team that builds software for warehouses all over the world. " * 10
SOTI = Posting(
    Source.FREEHIRE,
    "ca",
    "soti-1",
    "SOTI",
    "Software Developer Intern (DevOps) (May 2027 12 Months)",
    ("Mississauga, Canada",),
    "https://freehire.me/api/v1/go/soti-1",
    LONG,
    origin="workday:soti.wd3.myworkdayjobs.com/SOTI-Next-Gen:/job/Mississauga/Software-Developer-Intern_R10826-1",
)
LISTED = Posting(
    Source.GITHUB,
    "SimplifyJobs/Summer2027-Internships",
    "s-1",
    "SOTI",
    "Software Developer Intern - Devops",
    ("Mississauga, ON, Canada",),
    "https://soti.wd3.myworkdayjobs.com/en-US/SOTI-Next-Gen/job/Mississauga/Software-Developer-Intern_R10826-1",
    "",
    terms=("Summer 2027",),
    degrees=("Bachelor's", "Master's"),
)


def merge(*postings: Posting) -> list[Tracked]:
    return unique(Tracked(posting, NOW - timedelta(days=age)) for age, posting in enumerate(postings))


def test_the_copy_with_a_text_wins_and_gets_what_the_list_knows() -> None:
    [job] = merge(LISTED, SOTI)
    assert job.posting.key == SOTI.key
    assert job.also == (LISTED.key,)
    assert (job.posting.terms, job.posting.degrees) == (LISTED.terms, LISTED.degrees)
    assert job.first_seen == NOW - timedelta(days=1)


def test_one_job_from_two_searches_is_no_copy_of_itself() -> None:
    [job] = merge(SOTI, SOTI, LISTED, LISTED)
    assert job.also == (LISTED.key,)


def test_a_job_is_found_again_under_another_id() -> None:
    def again(posting: Posting) -> bool:
        return find_again(SOTI, [Tracked(replace(posting, id="new"), NOW)]) is not None

    without_number = replace(SOTI, origin=None, url="")
    assert again(replace(SOTI, title="Another title"))  # It has the same number.
    assert again(without_number)
    assert not again(replace(without_number, locations=("Calgary, Canada",)))
    assert not again(replace(without_number, title="Data Analyst Intern"))
    assert find_again(SOTI, []) is None


def test_the_board_of_the_company_wins_over_every_list() -> None:
    own = replace(
        SOTI, source=Source.LEVER, board="soti", id="1", url="https://jobs.lever.co/soti/1", origin=None
    )
    [job] = merge(LISTED, SOTI, own)
    assert job.posting.source is Source.LEVER
    assert set(job.also) == {LISTED.key, SOTI.key}


def test_the_same_number_is_the_same_job_under_any_title() -> None:
    assert len(merge(SOTI, replace(LISTED, title="Developer Co-op", locations=("Remote",)))) == 1


def test_another_number_with_the_same_title_on_one_board_is_another_job() -> None:
    other = replace(LISTED, id="s-2", url=LISTED.url.replace("R10826", "R10900"))
    assert len(merge(LISTED, other)) == 2


def test_one_name_and_one_city_in_two_lists_is_one_job() -> None:
    first = replace(LISTED, url="https://go.vansh.nyc/1", board="vanshb03/Summer2027-Internships")
    second = replace(LISTED, title="DevOps Software Developer (Intern) - Summer 2027", url="https://a.test")
    assert len(merge(first, second)) == 1
    assert len(merge(first, replace(second, locations=("Vancouver, BC, Canada",)))) == 2


def test_two_lengths_are_two_jobs() -> None:
    long_one = replace(SOTI, origin=None)
    short_one = replace(
        SOTI, id="soti-2", title="Software Developer Intern (DevOps) (May 2027 4 Months)", origin=None
    )
    assert len(merge(long_one, short_one)) == 2


def test_one_text_under_two_names_of_the_company_is_one_job_in_a_list() -> None:
    first = replace(SOTI, id="a", company="Demonware", origin="greenhouse:1")
    second = replace(SOTI, id="b", company="Activision", origin="lever:2")
    assert len(merge(first, second)) == 1
    # The company itself can really have two openings with one text.
    assert len(merge(*(replace(job, source=Source.RECRUITEE, url="") for job in (first, second)))) == 2


def test_a_short_text_can_be_the_same_by_chance() -> None:
    first = replace(SOTI, id="a", company="Demonware", origin=None, text="Join our team")
    assert len(merge(first, replace(first, id="b", company="Activision"))) == 2


def test_the_employer_is_the_company_that_the_text_names() -> None:
    title = "Student, Data Engineering, Analytics & AI (Summer 2027, 8 Months)"
    text = "Oxford Properties is a global real estate investor. " + LONG
    real = replace(
        SOTI, id="o", company="Oxford Properties Group", title=title, origin=None, url="", text=text
    )
    [job] = merge(replace(real, id="m", company="Maple 8", title=f"{title} NEW"), real)
    assert job.posting.company == "Oxford Properties Group"
    [job] = merge(replace(real, id="m", company="Maple 8"), replace(real, id="n", company="Pension Jobs"))
    assert job.posting.company == "Maple 8"


def test_a_real_name_is_better_than_an_account_name() -> None:
    account = replace(SOTI, id="0", company="soti")
    [job] = merge(account, SOTI)
    assert job.posting.company == "SOTI"


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Royal Bank of Canada", "RBC"),
        ("Bank of Montreal", "BMO"),
        ("IBM Canada", "International Business Machines (IBM)"),
        ("Ciena Corp.", "ciena"),
    ],
)
def test_two_names_of_one_company(one: str, other: str) -> None:
    assert company_key(one) == company_key(other)
