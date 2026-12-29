"""Unless a comment says "made up", every sentence here is from a real posting seen on 2026-12-29."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from coop.boards import parse_board
from coop.facts import (
    Degree,
    Education,
    Experience,
    Facts,
    Graduation,
    Method,
    Months,
    Season,
    Start,
    Status,
    WorkAuthorization,
    YearMonth,
)
from coop.models import Board, Posting, Source
from coop.rules import extract

B, M, P, ANY = Degree.BACHELOR, Degree.MASTER, Degree.PHD, Degree.ANY


def read(text: str = "", title: str = "Intern") -> Facts:
    published = datetime(2026, 12, 1, tzinfo=UTC)
    return extract(Posting(Source.LEVER, "b", "1", "C", title, (), "", text, published_at=published))


@pytest.mark.parametrize(
    ("text", "months"),
    [
        ("Duration: 4 to 12 months", Months(4, 12)),
        ("Duration: 4, 8 or 12 months", Months(4, 12)),
        ("Internships are 4–6 months and available in London, Sunnyvale and Vancouver.", Months(4, 6)),
        ("This four-month internship runs from January to April 2027.", Months(4, 4)),
        ("Over a 12–16 week internship, you will own a well-scoped project", Months(3, 4)),
        ("Authorized to work in Canada and available for 4 or more months.", Months(4, None)),
        ("Available for a full-time, 8+ month internship beginning May 2027", Months(8, None)),
        ("Able to work full-time, on-site for a minimum of 16 consecutive weeks", Months(4, None)),
        ("Can commit to 3 months at least.", Months(3, None)),
        ("Duration: 6 months to 1 Year", Months(6, 12)),
        ("Durée de stage\n6 mois", Months(6, 6)),
        ("Ability to participate in a paid full-time internship between May–August, 2027.", Months(4, 4)),
        ("May 17, 2027 - December 17, 2027", Months(7, 7)),
        ("Duration\n4 months, starting in May 2027", Months(4, 4)),  # made up
    ],
)
def test_term_length(text: str, months: Months) -> None:
    assert read(text).term_length.value == months


def test_term_length_from_the_title() -> None:
    assert read(title="Software Intern (May - December 2027)").term_length.value == Months(8, 8)
    assert read(title="RF Engineering Intern (May 2027) (8-16 months)").term_length.value == Months(8, 16)


def test_two_different_lengths_are_unclear_and_both_are_quoted() -> None:
    fact = read("Duration: 4 months\nThis is a 12 month position.").term_length  # made up
    assert fact.status is Status.UNCLEAR
    assert fact.quotes == ("Duration: 4 months", "This is a 12 month position.")


def test_length_without_context_is_unclear() -> None:
    text = "Competitive compensation of $6000.00 Canadian dollars per month for 4 months"
    fact = read(text).term_length
    assert (fact.status, fact.value, fact.quotes) == (Status.UNCLEAR, None, (text,))


@pytest.mark.parametrize(
    "text",
    [
        "This is a full-time, hybrid internship offering $20 per hour for 40 hours per week.",
        "We can adjust up to two weeks earlier for students returning to school before the program concludes.",
        "3 weeks paid vacation for full-time employees",  # made up
        "6 months of experience as an intern",  # made up
    ],
)
def test_other_months_and_weeks_are_not_the_term(text: str) -> None:
    assert read(text).term_length.status is Status.UNKNOWN


@pytest.mark.parametrize(
    ("title", "text", "start"),
    [
        ("Electrical Intern (Fall 26)", "", Start(2026, None, Season.FALL)),
        ("Software Engineer Intern (Summer '27)", "", Start(2027, None, Season.SUMMER)),
        ("May 2027 Geology Co-op", "", Start(2027, 5, None)),
        ("Intern", "for 16 weeks starting in January 2027.", Start(2027, 1, None)),
        ("Intern", "You are available for a May or June 2027 start date", Start(2027, 5, None)),
        ("Intern", "for 12 weeks beginning January, February, or March 2027", Start(2027, 1, None)),
        ("Intern", "It will run from mid-May through mid-November 2027", Start(2027, 5, None)),
        ("Intern", "for the Winter 2027 term, starting in January.", Start(2027, None, Season.WINTER)),
    ],
)
def test_start(title: str, text: str, start: Start) -> None:
    assert read(text, title).start.value == start


def test_title_and_text_that_disagree_are_unclear() -> None:
    title, line = "Stagiaire en développement logiciel - Été 2027", "Software Developer Intern, Winter 2027"
    fact = read(line, title).start
    assert (fact.status, fact.quotes) == (Status.UNCLEAR, (title, line))


@pytest.mark.parametrize(
    "title",
    ["Software Engineer, Intern (Summer)", "AI/ML Engineer Intern (2027)", "Intern (Winter/Spring 2027)"],
)
def test_half_a_start_date_is_unclear(title: str) -> None:
    assert read(title=title).start.status is Status.UNCLEAR


@pytest.mark.parametrize(
    "text",
    [
        "with the expectation of graduating in winter 2027 or spring/summer 2028.",
        "enrolled in an undergraduate program with an expected graduation date of Spring 2028",
        "Application Deadline: January 31st, 2027",
        "Collection of Summer 2024 Intern Projects",
    ],
)
def test_other_dates_are_not_the_start(text: str) -> None:
    assert read(text).start.status is Status.UNKNOWN


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("have no more than 2 years of full-time work experience, and", Experience(None, 2)),
        ("2–5 years of experience writing embedded C/C++ firmware", Experience(2, 5)),
        ("Maximum 3 years of experience", Experience(None, 3)),  # made up
        ("At least one year of experience with Python", Experience(1, None)),  # made up
        ("3+ years of professional experience", Experience(3, None)),  # made up
    ],
)
def test_experience(text: str, years: Experience) -> None:
    assert read(text).experience.value == years


@pytest.mark.parametrize(
    "text",
    [
        "At least 1 year of university education, or equivalent work experience.",
        "in a related technical field, with 3+ years completed and returning to studies after the internship.",
        "We’ve built a reputation as the global market leader for geolocation compliance solutions for over 10 years.",
        "Our team has a combined 40 years of experience",  # made up
        "Preferred:\n3 years of experience with Go",  # made up
    ],
)
def test_other_years_are_not_required_experience(text: str) -> None:
    assert read(text).experience.status is Status.UNKNOWN


@pytest.mark.parametrize(
    ("text", "education"),
    [
        ("Currently pursuing a BS, MS, or PhD in EE, ECE, CE, or CS.", Education((B, M, P), True)),
        ("You are pursuing a B.S. or M.S. Degree in Computer Science", Education((B, M), True)),
        ("Pursuing an M.S. or Ph.D., preferably from a top-tier university.", Education((M, P), True)),
        (
            "Active enrollment in an undergraduate or graduate engineering degree program",
            Education((B, M), True),
        ),
        ("Currently pursuing a bachelor’s degree or higher in Finance", Education((B, M, P), True)),
        ("3rd year or higher pursuing a Bachelor’s Degree in Electrical Engineering", Education((B,), True)),
        ("Currently pursuing a degree in Computer Science", Education((ANY,), True)),
        ("Working towards an Undergraduate degree in Mechanical Engineering", Education((B,), True)),
        ("Bachelor’s degree in Computer Science or a related field.", Education((B,), False)),
        (
            "Currently pursuing or recently completed a Master’s or PhD in computer science, robotics",
            Education((M, P), False),
        ),
        ("BS/MS degree (completed or in progress) in Electrical Engineering", Education((B, M), False)),
        ("Tu prépares un diplôme de niveau Bac+5 (Master 2 ou dernière année)", Education((M,), True)),
        (
            "Currently enrolled in a bachelor's degree in software engineering; final-year students are preferred.",
            Education((B,), True),
        ),
    ],
)
def test_education(text: str, education: Education) -> None:
    assert read(text).education.value == education


def test_a_wish_is_not_a_requirement() -> None:
    assert read("Bonus Points:\nMaster’s degree in Computer Science").education.status is Status.UNKNOWN
    assert read("PhD degree preferred").education.status is Status.UNCLEAR  # made up


def test_requirements_after_a_wish_list_count_again() -> None:
    text = "Nice to have:\nPhD degree\nRequirements:\nCurrently pursuing a Master's degree"  # made up
    assert read(text).education.value == Education((M,), True)


def test_pay_by_degree_is_not_a_requirement() -> None:
    text = "The hourly rate for this position is $47/hr for Undergrad and $58/hr for PhD students"
    assert read(text).education.status is Status.UNKNOWN


@pytest.mark.parametrize(
    ("text", "first", "last"),
    [
        ("graduating between Fall 2027 to Summer 2028.", (2027, 8), (2028, 9)),
        ("You plan to graduate in December 2027 or later", (2027, 12), None),
        ("Graduation date of December 2027 through June 2028", (2027, 12), (2028, 6)),
        ("Graduating Spring 2028 or earlier with a Bachelor's degree", None, (2028, 6)),
        ("in a graduate program with a graduation date of Winter 2027/Summer 2028", (2027, 1), (2028, 9)),
    ],
)
def test_graduation(text: str, first: tuple[int, int] | None, last: tuple[int, int] | None) -> None:
    expected = Graduation(first and YearMonth(*first), last and YearMonth(*last))
    assert read(text).graduation.value == expected


def test_returning_to_school() -> None:
    assert read("Intent to return to the degree program after the internship/co-op.").returns_to_school.value
    assert read("have at least one semester of school remaining post internship").returns_to_school.value
    offer = read("Interns who do great work can earn a return internship offer")
    assert offer.returns_to_school.status is Status.UNKNOWN


def test_only_for_one_school() -> None:
    text = (
        "this internship is only open to students enrolled in the MScAC program at the University of Toronto."
    )
    assert read(text).school.value == "University of Toronto"
    title = "Software Development Intern - Waterloo University - Web3 Core"
    assert read(title=title).school.value == "Waterloo University"
    assert read("Experience on a university design team").school.status is Status.UNKNOWN


@pytest.mark.parametrize(
    ("text", "answer"),
    [
        (
            "Applicants must be a Canadian citizen or permanent resident of Canada.",
            WorkAuthorization.CITIZEN_OR_RESIDENT,
        ),
        (
            "Legal authorization to work in Canada (e.g., citizen, permanent resident, or valid work permit)",
            WorkAuthorization.MUST_BE_AUTHORIZED,
        ),
        ("Be a Canadian Citizen, or eligible to work in Canada;", WorkAuthorization.MUST_BE_AUTHORIZED),
        ("This position is not eligible for immigration sponsorship.", WorkAuthorization.NO_SPONSORSHIP),
        ("Relocation support and visa sponsorship where applicable", WorkAuthorization.SPONSORSHIP),
        (
            "Due to U.S. export laws, the Company must ensure compliance when transferring technology to nationals"
            " of certain countries",
            WorkAuthorization.EXPORT_CONTROL,
        ),
    ],
)
def test_work_authorization(text: str, answer: WorkAuthorization) -> None:
    assert read(text).work_authorization.value == answer


def test_equal_opportunity_text_is_not_a_work_rule() -> None:
    text = "considered regardless of race, religion, national origin, citizenship status or veteran status"
    assert read(text).work_authorization.status is Status.UNKNOWN


def test_sentences_without_a_space_between_them_are_still_separate() -> None:
    text = "graduating between Fall 2027 to Summer 2028.You are available for a May or June 2027 start date"
    facts = read(text)
    assert facts.start.quotes == ("You are available for a May or June 2027 start date",)
    assert facts.graduation.quotes == ("graduating between Fall 2027 to Summer 2028.",)


def test_an_empty_posting_is_all_unknown() -> None:
    facts = read()
    assert {getattr(facts, name).status for name in Facts.__dataclass_fields__} == {Status.UNKNOWN}


def test_every_quote_is_word_for_word_in_the_posting() -> None:
    quotes = 0
    for source in Source:
        body = (Path(__file__).parent / "samples" / f"{source}.json").read_bytes()
        for posting in parse_board(Board(source, "example", "Example"), body):
            facts = extract(posting)
            for name in Facts.__dataclass_fields__:
                for quote in getattr(facts, name).quotes:
                    quotes += 1
                    assert quote in posting.title or quote in posting.text
    assert quotes >= 5


# The postings here are from 2026-12-01, see read().
@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("Application Deadline: January 31st, 2027", date(2027, 1, 31)),
        ("Application Deadline: 22nd January 2027", date(2027, 1, 22)),
        ("Application closes: Sunday, February 14th, 2027", date(2027, 2, 14)),
        ("Applications close: 16 Dec 2026", date(2026, 12, 16)),
        ("Please note that applications close on January 4th at midnight.", date(2027, 1, 4)),
        ("Please note: application window closes on January 29, 2027.", date(2027, 1, 29)),
        ("Please apply to the role no later than Dec 21st", date(2026, 12, 21)),
        ("Close Date 3rd of January 2027", date(2027, 1, 3)),
        ("Deadline to apply\nJanuary 3rd, 2027", date(2027, 1, 3)),  # made up
        ("Please apply by December 1.", date(2026, 12, 1)),  # made up
    ],
)
def test_deadline(text: str, day: date) -> None:
    fact = read(text).deadline
    assert (fact.value, fact.quotes, fact.method) == (day, (text,), Method.RULE)


@pytest.mark.parametrize(
    "text",
    [
        "All applications are being reviewed on a rolling basis.",
        "Deadline to apply: None.",
        "Clear writing and calm coordination under deadline pressure.",
        "The role closes the gap between research and product. You start in May 2027.",  # made up
    ],
)
def test_no_deadline(text: str) -> None:
    assert read(text).deadline.status is Status.UNKNOWN


def test_a_deadline_that_cannot_be_right_is_unclear() -> None:
    # The job was posted in November 2026, so the company means 2027, or the job is old.
    fact = read("Application Deadline: January 3rd, 2026").deadline
    assert (fact.status, fact.quotes) == (Status.UNCLEAR, ("Application Deadline: January 3rd, 2026",))
    assert read("Apply by February 30, 2027").deadline.status is Status.UNCLEAR  # made up


def test_the_field_of_the_board_wins_and_has_no_quote() -> None:
    posting = Posting(
        Source.GREENHOUSE, "b", "1", "C", "Intern", (), "", "Apply by May 3, 2027", deadline=date(2027, 1, 5)
    )
    fact = extract(posting).deadline
    assert (fact.value, fact.quotes, fact.method) == (date(2027, 1, 5), (), Method.FIELD)
