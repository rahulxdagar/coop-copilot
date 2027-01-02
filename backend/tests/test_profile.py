from dataclasses import replace
from datetime import date

import pytest

from coop.facts import Degree, Months, YearMonth
from coop.models import Posting, Source
from coop.profile import Level, Profile, flags, load_profile, profile_from_json
from coop.rules import extract
from coop.topics import Topic, topic

ME = Profile(
    degree=Degree.MASTER,
    graduation=YearMonth(2028, 4),
    school="University of Example",
    years_of_experience=4,
    wanted_months=Months(4, 12),
    citizen_or_permanent_resident=False,
    available_from=YearMonth(2027, 5),
    speaks_french=False,
    in_coop_program=False,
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
        ("Funded by Canada Summer Jobs", "Paid by a program for citizens and permanent residents"),
        ("Starting in January 2027", "Starts in January 2027, you can start in May 2027"),
        ("Internship in winter 2027", "Starts in winter 2027, you can start in May 2027"),
        ("Start date: immediately", "Starts right away, you can start in May 2027"),
        ("Fluency in French and English", "Asks for French"),
        ("You are registered in a co-op program", "Only for students in a co-op program"),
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
        "Starting in May 2027",
        "Internship in summer 2027",
        "Internship in fall 2027",
        "French is an asset",
        "Apply by December 29, 2026",
        "This job is only open to students of Example University",
        "Must be legally authorized to work in Canada",
        "Duration: 8 months\nStarting in May 2027\nMust return to school after the internship",
        "Join us",
    ],
)
def test_no_conflict(text: str) -> None:
    assert flags(extract(posting(text)), ME, TODAY) == ()


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            "This position does not provide work permit sponsorship.",
            "No sponsorship, so your own work permit must cover this job",
        ),
        (
            "Our 12-week internship program",
            "Lasts 3 months, you want 4 to 12 months. Ask if your school accepts it",
        ),
        ("1 to 2 years of experience", "Asks for 1 to 2 years of experience, you have 4"),
        ("Internship in spring 2027", "Spring can mean January, and you can start in May 2027"),
        ("We have an immediate internship opening", "They want somebody soon, you can start in May 2027"),
        ("We support a French-speaking work environment", "You may need French"),
        ("Fluency in Mandarin is required", "Asks for Mandarin"),
        ("At least one publication in a top conference", "Asks for research papers that you have published"),
        ("There is no immediate opening at this time", "There is no job yet, only a list for later"),
        ("Must obtain a security clearance", "Needs a security clearance, so ask if your status allows it"),
        (
            "Candidates must be in penultimate year",
            "Only for students in a certain year, so compare it with yours",
        ),
        ("Completed two co-op terms", "Asks for experience that this app cannot compare with yours"),
        ("Only U.S. nationals may apply", "Says something about citizenship that this app cannot judge"),
    ],
)
def test_something_to_check(text: str, message: str) -> None:
    [flag] = flags(extract(posting(text)), ME, TODAY)
    assert (flag.level, flag.message, flag.quotes) == (Level.CHECK, message, (text,))


@pytest.mark.parametrize(
    "text",
    [
        "Must be a Canadian citizen or permanent resident",
        "Funded by Canada Summer Jobs",
        "Must obtain a security clearance",
        "Starting in January 2027",
        "Start date: immediately",
        "Fluency in French and English",
        "You are registered in a co-op program",
    ],
)
def test_somebody_else_has_no_problem_with_it(text: str) -> None:
    somebody = replace(
        ME, citizen_or_permanent_resident=True, available_from=None, speaks_french=True, in_coop_program=True
    )
    assert flags(extract(posting(text)), somebody, TODAY) == ()


def test_a_job_without_a_text_has_to_be_opened() -> None:
    [flag] = flags(extract(posting("")), ME, TODAY)
    assert (flag.level, flag.message) == (Level.CHECK, "Only the title was read, so open the posting")


def test_the_web_app_can_save_skills_and_resumes() -> None:
    saved = {
        "degree": "master",
        "graduation": {"year": 2028, "month": 4},
        "school": "",
        "years_of_experience": 1,
        "wanted_months": {"minimum": 4, "maximum": 8},
        "citizen_or_permanent_resident": False,
        "skills": ["Python", "SQL"],
        "resumes": {"software": "SWE"},
    }
    me = profile_from_json(saved)
    assert (me.skills, me.resumes) == (("Python", "SQL"), (("software", "SWE"),))
    mistakes: tuple[dict[str, object], ...] = (
        {"skills": "Python"},
        {"skills": [1]},
        {"skills": ["x" * 61]},
        {"skills": ["x"] * 301},
        {"resumes": {"chips": "A"}},
        {"resumes": {"ai": ""}},
        {"resumes": []},
    )
    for wrong in mistakes:
        with pytest.raises(ValueError, match=r"skill|resume"):
            profile_from_json(saved | wrong)


def test_being_available_since_last_month_is_no_problem() -> None:
    me = replace(ME, available_from=YearMonth(2026, 11))
    assert flags(extract(posting("Start date: immediately")), me, TODAY) == ()


def test_profile_from_before_the_newest_questions() -> None:
    old = """{"degree": "master", "graduation": "2028-04", "school": "X", "years_of_experience": 1,
        "wanted_months": [4, 8], "citizen_or_permanent_resident": false}"""
    me = load_profile(old)
    assert (me.available_from, me.speaks_french, me.in_coop_program) == (None, False, True)
    new = load_profile(
        old.replace("{", '{"available_from": "2027-05", "speaks_french": true, "in_coop_program": false,')
    )
    assert (new.available_from, new.speaks_french, new.in_coop_program) == (YearMonth(2027, 5), True, False)


SOFTWARE, OTHER, UNSURE = Topic.SOFTWARE, Topic.OTHER, Topic.UNSURE


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Software Engineer, Intern (Summer)", SOFTWARE),
        ("AI/ML Engineer Intern (2027)", SOFTWARE),
        ("Stagiaire en développement logiciel - Été 2027", SOFTWARE),
        ("Data Science Intern, Algorithms (Summer 2027 - Toronto)", SOFTWARE),
        ("Financial Data Analyst Intern, Technical Operations", SOFTWARE),
        ("BI Intern", SOFTWARE),  # made up
        ("GenAI Engineer Co-op", SOFTWARE),
        ("Systems Analyst Intern (May 2027)", SOFTWARE),
        ("Security Engineering Intern", SOFTWARE),
        ("Data Analytics Development Student", SOFTWARE),
        ("Software Development Student", SOFTWARE),
        ("Internship Program", UNSURE),
        ("2027 Student Experience Program (Co-op / Summer Intern)", UNSURE),
        ("General Internship Opportunities", UNSURE),
        ("Summer Student - General", UNSURE),
        ("Civil Maintenance Development Student", OTHER),
        ("Business Development Intern", OTHER),
        ("Sales Development Representative Intern (Summer 2027, Toronto)", OTHER),
        ("Sales Engineering Co-Op", OTHER),
        ("Mechanical Analysis Intern (May 2027) (12 months)", OTHER),
        ("Hardware Intern - AI HW & SoC (Canada)", OTHER),
        ("Hardware Field Quality Engineer Intern (Summer 2027)", OTHER),
        ("Product Marketing Intern, Private Markets Data", OTHER),
        ("Product Management Intern (2027) - Belgrade", OTHER),
        ("Data Entry Student", OTHER),  # made up
        ("Content Design Intern (Summer 2027)", OTHER),
        ("Design Engineering Intern (Coming Soon!)", OTHER),
        ("Étudiant stagiaire en simulation thermique", OTHER),
        ("Make it count: Finance Intern", OTHER),  # made up: "it" is not IT
    ],
)
def test_topic(title: str, expected: Topic) -> None:
    assert topic(posting("", title)) is expected


def test_the_text_decides_when_the_title_does_not_say() -> None:
    text = "You write Python and PyTorch, and you study computer science."
    assert topic(posting(text, "Intern, FORGE")) is SOFTWARE
    assert topic(posting("You know some Python.", "Intern, FORGE")) is OTHER
    assert topic(posting(text, "Mechanical Engineering Intern")) is OTHER
