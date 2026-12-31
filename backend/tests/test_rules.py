"""Unless a comment says "made up", every sentence here is from a real posting seen in December 2026."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from coop.boards import parse_board
from coop.facts import (
    Degree,
    Education,
    Experience,
    Fact,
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
        ("Huawei Canada has an immediate 8-12month Co-op openings for a Researcher role.", Months(8, 12)),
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
        "Si vous détenez un permis d’étudiant international, les délais de vérification de sécurité peuvent prendre"
        " jusqu’à 8 semaines.",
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
        ("2027 Summer Student Opportunities, 4 months", "", Start(2027, None, Season.SUMMER)),
        ("2027 CFO, Summer AI & Data Scientist Intern (12 Months)", "", Start(2027, None, Season.SUMMER)),
        ("Summer Intern 2027 - Global Macro Research Analyst", "", Start(2027, None, Season.SUMMER)),
        ("Java Developer Intern - Hiver/Winter 2027", "", Start(2027, None, Season.WINTER)),
        ("Intern", "for 12 weeks, starting May/June 2027.", Start(2027, 5, None)),
        (
            "Intern",
            "A co-op starting May 2027\nApplicants will hear back from a recruiter by January 2027.",
            Start(2027, 5, None),
        ),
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
    [
        "Software Engineer, Intern (Summer)",
        "AI/ML Engineer Intern (2027)",
        "Intern (Winter/Spring 2027)",
        "Shell Assessed Internship Programme (January/May 2027)",
    ],
)
def test_half_a_start_date_is_unclear(title: str) -> None:
    assert read(title=title).start.status is Status.UNCLEAR


def test_a_period_that_can_move_is_unclear() -> None:
    text = "Indicative internship period: [April–October 2027, other periods possible]."
    assert read(text).start.status is Status.UNCLEAR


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
        ("Typically between 1- 2 years of relevant intern or project work experience", Experience(1, 2)),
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
        "With over 80 years of experience, SNCF Voyageurs operates under multiple commercial brands",
        "As a full-time employee, we would require 5 - 7 years of experience, however we are looking for motivated"
        " individuals with a strong desire to learn.",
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
        ("In pursuit of Bachelor, Master, or PhD degree in Computer Science", Education((B, M, P), True)),
        (
            "Enrolled as Master or Ph.D. student in Computer Science, AI, or related field.",
            Education((M, P), True),
        ),
        ("Currently pursuing a PhD or Master Degree in Computer Science", Education((M, P), True)),
        ("Bachelors, Master/PhD degree in Computer Science", Education((B, M, P), False)),
        ("Currently enrolled in Bachelor or Mater program in Computer Science", Education((B, M), True)),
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


@pytest.mark.parametrize(
    "text",
    [
        "* If you are not returning back to school (i.e. are graduating in August 2027), you must require the full"
        " 4-months work term as a mandatory component to in order to graduate successfully.",
        "with an expected graduation date of April 2029 preferred",
    ],
)
def test_a_graduation_date_that_nobody_needs(text: str) -> None:
    assert read(text).graduation.status is Status.UNKNOWN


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
    text = "SOTI is home to many faiths, cultures, and nationalities."
    assert read(text).work_authorization.status is Status.UNKNOWN


def test_citizens_who_only_come_first_are_unclear() -> None:
    text = "preference may be given to Canadian citizens and permanent residents."
    assert read(text).work_authorization.status is Status.UNCLEAR


def test_a_work_permit_is_enough_next_to_citizenship() -> None:
    text = "you are confirming you possess either a Canadian citizenship, permanent resident status or work permit."
    assert read(text).work_authorization.value is WorkAuthorization.MUST_BE_AUTHORIZED


def test_sentences_without_a_space_between_them_are_still_separate() -> None:
    text = "graduating between Fall 2027 to Summer 2028.You are available for a May or June 2027 start date"
    facts = read(text)
    assert facts.start.quotes == ("You are available for a May or June 2027 start date",)
    assert facts.graduation.quotes == ("graduating between Fall 2027 to Summer 2028.",)


def test_a_posting_without_a_text_is_marked_and_the_rest_is_unknown() -> None:
    facts = read()
    assert facts.unread.value
    others = [name for name in Facts.__dataclass_fields__ if name != "unread"]
    assert {getattr(facts, name).status for name in others} == {Status.UNKNOWN}
    assert read("Join us").unread.status is Status.UNKNOWN


def listed(
    title: str = "Intern", text: str = "", terms: tuple[str, ...] = (), degrees: tuple[str, ...] = ()
) -> Facts:
    return extract(
        Posting(Source.GITHUB, "b", "1", "C", title, (), "", text, terms=terms, degrees=degrees)
    )  # made up


def test_the_term_of_a_list_counts_if_the_posting_does_not_say() -> None:
    summer = Start(2027, None, Season.SUMMER)
    assert listed(terms=("Summer 2027",)).start == Fact(summer, (), Status.FOUND, Method.FIELD)
    assert listed(terms=("Summer 2027", "Fall 2027")).start.status is Status.UNCLEAR
    assert listed("Intern, Winter 2027", terms=("Summer 2027",)).start.value == Start(
        2027, None, Season.WINTER
    )


def test_the_degrees_of_a_list_count_only_without_a_text() -> None:
    assert listed(degrees=("Bachelor's", "PhD")).education.value == Education((B, P), enrolled=True)
    assert listed("PhD Intern", degrees=("Bachelor's",)).education.value == Education((P,), enrolled=True)
    assert listed(degrees=("MBA",)).education.status is Status.UNCLEAR
    assert listed(text="Join us", degrees=("Bachelor's",)).education.status is Status.UNKNOWN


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


def test_french_graduation_date_is_not_a_start_date() -> None:
    title = "Stagiaire en ingénierie d'industrialisation (été 2027)"
    text = "Être inscrit à un programme de baccalauréat, avec une fin d'études prévue entre décembre 2027 et l'été 2028"
    assert read(text, title).start.value == Start(2027, None, Season.SUMMER)


@pytest.mark.parametrize(
    "text",
    [
        "We will only consider candidates looking for end of studies internships (Master or Phd)",
        "Candidates must be in penultimate year of study",
        "Currently completing the final year of a Master's degree or in the late stages of a PhD in AI",
        "Students in their penultimate year of study",  # made up
    ],
)
def test_a_year_of_study_is_unclear(text: str) -> None:
    fact = read(text).graduation
    assert (fact.status, fact.quotes) == (Status.UNCLEAR, (text,))


@pytest.mark.parametrize(
    "text",
    [
        "We give preference to students in their final year of study, and we also welcome others.",
        "Students say that last year's interns loved it here.",  # made up
    ],
)
def test_other_mentions_of_a_year_do_not_count(text: str) -> None:
    assert read(text).graduation.status is Status.UNKNOWN


@pytest.mark.parametrize(
    "text",
    [
        "Completed one or more Co-op terms of firmware or embedded software development.",
        "At least 1 previous Software Engineering internship or equivalent relevant experience",
    ],
)
def test_earlier_terms_are_unclear_experience(text: str) -> None:
    assert read(text).experience.status is Status.UNCLEAR


def test_only_us_persons_means_citizens_or_residents() -> None:
    text = "To comply with these requirements, applicants must qualify as a US Person."
    assert read(text).work_authorization.value is WorkAuthorization.CITIZEN_OR_RESIDENT


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("Start Date: Immediately (January 2027)", Status.FOUND),
        ("Start Date: As soon as possible", Status.FOUND),
        ("Software Engineer, Early Career — Immediate Start", Status.FOUND),
        ("Huawei Canada has an immediate 8 to 12 month internship opening for a Researcher.", Status.UNCLEAR),
        ("There is no immediate opening at this time, but candidates may be contacted.", Status.UNKNOWN),
        (
            "You'll pair-program with the team immediately and ship features within your first week.",
            Status.UNKNOWN,
        ),
        (
            "Please submit the following materials as soon as possible via the application below.",
            Status.UNKNOWN,
        ),
    ],
)
def test_starts_now(text: str, status: Status) -> None:
    fact = read(text).starts_now
    assert fact.status is status
    assert fact.quotes == (() if status is Status.UNKNOWN else (text,))


@pytest.mark.parametrize(
    "text",
    [
        "Professional proficiency in French and English, written and spoken (required)",
        "Strong communication and collaboration skills in both French and English",
        "- You need to be comfortable working in French.",
        "Working knowledge of French",  # made up
        "Basic English, fluent French",  # made up
        "Solides compétences en communication orale et écrite en français et en anglais.",
        "Maîtrise professionnelle du français et de l'anglais, à l'écrit comme à l'oral (obligatoire)",
        "Bilingual French/English written and spoken is mandatory for this role",
        "Français, Anglais.",
    ],
)
def test_french_is_asked(text: str) -> None:
    fact = read(text).french
    assert (fact.value, fact.quotes) == (True, (text,))


@pytest.mark.parametrize(
    "text",
    [
        "French is a strong asset.",
        "Excellent oral and written communication skills in English (French, a plus)",
        "Professional fluency in both French and English is highly valued, but not required.",
        "You will work with the whole team in Montreal.\nLa maîtrise du français est un atout.",  # made up
        "Strong communication skills",
        "Preferred\nFluency in French",  # made up
        "Desirable requirements: A working knowledge of a second language (Arabic, Chinese, French, or Spanish).",
    ],
)
def test_french_is_not_asked(text: str) -> None:
    assert read(text).french.status is Status.UNKNOWN


@pytest.mark.parametrize(
    "text",
    [
        "Huawei aims to support a French-speaking work environment for its employees in Quebec.",
        "We have taken steps to avoid requiring a language other than French for this position.",
        "Basic French is required",  # made up
        "Fluent English and beginner-level French",  # made up
        "Notions de français",  # made up
        "Good communications skills in English and French (or willingness to learn)",
        "Candidates considered for a Quebec position must be fluent in French.",
        "Montreal posting additionally requires fluency in French.",
        "Ce stage vous permettra de mettre en pratique vos connaissances et de créer du contenu.",
    ],
)
def test_french_may_be_needed(text: str) -> None:
    fact = read(text).french
    assert (fact.status, fact.quotes) == (Status.UNCLEAR, (text,))


def test_other_language() -> None:
    text = "*Please note that fluency in both English and Mandarin is required for this position."
    assert read(text).other_language.value == "Mandarin"
    assert read("Fluent in Spanish. This is a big plus").other_language.value == "Spanish"
    assert read("German is a plus for working with VWG teams in Berlin.").other_language.value is None
    assert read("Fluent in polish and craft").other_language.value is None  # made up


@pytest.mark.parametrize(
    "text",
    [
        "Applicants must be enrolled in a co-op program and be registered for an official co-op work term",
        "Co-ops are only available to students enrolled in a co-op program.",
        "Currently enrolled in a university and registered with the school’s co-op program.",
    ],
)
def test_coop_program(text: str) -> None:
    facts = read(text)
    assert facts.coop_program.value
    assert facts.education.value in (None, Education((ANY,), True))


def test_coop_term_alone_does_not_ask_for_a_coop_program() -> None:
    assert not read("Term: 4-month internship or co-op term").coop_program.value


def test_clearance() -> None:
    for text in (
        "The successful candidate must be able to work in Canada and obtain Reliability Status.",
        "You must be eligible for a security clearance",
        "Successful candidate must possess (or be eligible to obtain) a CGP security clearance.",
    ):
        assert read(text).clearance.quotes == (text,)
    assert not read("Public sector security clearance is an asset").clearance.value
    assert not read("Candidates must undergo a criminal records check upon hire").clearance.value


@pytest.mark.parametrize(
    ("text", "asked"),
    [
        ("Proven research record by having at least one paper as the first author in top tier venues", True),
        ("A record of publication in top conferences/journals", True),
        ("Publications in venues such as NeurIPS, ICML, ICLR", True),
        ("Contribute to research outputs, including patents and publications in top-tier venues.", False),
        (
            "Evidence of research excellence through publications, open-source contributions, or equivalent work.",
            False,
        ),
        ("Publish research findings in top-tier conferences and journals", False),
        ("Publications in top-tier venues such as NeurIPS or AAAI are an asset.", False),
    ],
)
def test_publications(text: str, *, asked: bool) -> None:
    assert bool(read(text).publications.value) is asked


def test_waiting_list() -> None:
    assert read(
        "This posting is used to build a talent pipeline for future opportunities at Float."
    ).waiting_list.value
    assert read(
        "There is no immediate opening at this time, but candidates may be contacted."
    ).waiting_list.value
    assert not read("Building a talent pipeline that is inspiring to the team").waiting_list.value
    assert not read("Join our Talent Community").waiting_list.value
    assert not read("From our expansive client base to growing talent pool").waiting_list.value


@pytest.mark.parametrize(
    ("text", "value", "status"),
    [
        # Made up, because no posting in our set names these programs.
        ("This position is funded by the Student Work Placement Program.", "subsidy", Status.FOUND),
        ("Applicants must meet the Canada Summer Jobs criteria.", "subsidy", Status.FOUND),
        ("Candidates must be eligible for a wage subsidy.", None, Status.UNCLEAR),
    ],
)
def test_wage_subsidy(text: str, value: str | None, status: Status) -> None:
    fact = read(text).work_authorization
    assert fact.value is (WorkAuthorization.SUBSIDY if value else None)
    assert (fact.status, fact.quotes) == (status, (text,))
