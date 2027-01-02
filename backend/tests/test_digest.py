from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from coop.digest import MOST_JOBS, Change, Email, FileSentLog, NotSent, send_new, write_email
from coop.facts import Degree, Months, YearMonth
from coop.matches import Match, match_all, read_all
from coop.models import Posting, Source
from coop.profile import Profile
from coop.tracking import Tracked

NOW = datetime(2026, 12, 29, 12, tzinfo=UTC)
ME = Profile(Degree.MASTER, YearMonth(2028, 4), "Example University", 4, Months(4, 12), False)
JOB = Posting(
    Source.LEVER, "x", "1", "Example", "Software Intern", ("Ottawa, ON",), "https://example.com/1", "Python"
)
OTHER = replace(JOB, id="2", title="Data Engineer Intern", url="https://example.com/2")


def matches(*postings: Posting, me: Profile = ME) -> list[Match]:
    return match_all(read_all(Tracked(posting, NOW) for posting in postings), me, NOW.date())


class Outbox:
    def __init__(self) -> None:
        self.sent: list[Email] = []

    def send(self, email: Email) -> None:
        self.sent.append(email)


class BrokenMailer:
    def send(self, email: Email) -> None:
        raise ConnectionError("no network")


def test_each_job_is_sent_once_even_after_a_restart(tmp_path: Path) -> None:
    outbox = Outbox()
    assert send_new(matches(JOB), FileSentLog(tmp_path / "sent.json"), outbox, NOW) == 1
    assert send_new(matches(JOB, OTHER), FileSentLog(tmp_path / "sent.json"), outbox, NOW) == 1
    assert send_new(matches(JOB, OTHER), FileSentLog(tmp_path / "sent.json"), outbox, NOW) == 0
    assert [email.subject for email in outbox.sent] == ["1 new co-op job", "1 new co-op job"]
    assert "Data Engineer Intern" in outbox.sent[1].text
    assert "Software Intern" not in outbox.sent[1].text


def test_same_job_under_another_id_is_not_sent_again(tmp_path: Path) -> None:
    outbox = Outbox()
    log = FileSentLog(tmp_path / "sent.json")
    twin = replace(JOB, id="9", locations=("Toronto, ON",))
    assert send_new(matches(JOB, twin), log, outbox, NOW) == 1
    assert send_new(matches(twin), log, outbox, NOW) == 0


def test_edited_job_is_not_sent_again(tmp_path: Path) -> None:
    log = FileSentLog(tmp_path / "sent.json")
    send_new(matches(JOB), log, Outbox(), NOW)
    assert send_new(matches(replace(JOB, text="Python and Go")), log, Outbox(), NOW) == 0


def test_failed_email_is_never_repeated_but_stays_visible(tmp_path: Path) -> None:
    file = tmp_path / "sent.json"
    with pytest.raises(ConnectionError):
        send_new(matches(JOB), FileSentLog(file), BrokenMailer(), NOW)
    assert send_new(matches(JOB), FileSentLog(file), Outbox(), NOW) == 0
    assert '"claimed"' in file.read_text()
    assert '"sent"' not in file.read_text()


class RefusingMailer:
    def send(self, email: Email) -> None:
        raise NotSent("address not verified")


def test_refused_email_is_tried_again(tmp_path: Path) -> None:
    log = FileSentLog(tmp_path / "sent.json")
    with pytest.raises(NotSent):
        send_new(matches(JOB), log, RefusingMailer(), NOW)
    assert send_new(matches(JOB), log, Outbox(), NOW) == 1


def test_no_new_jobs_means_no_email(tmp_path: Path) -> None:
    outbox = Outbox()
    assert send_new([], FileSentLog(tmp_path / "sent.json"), outbox, NOW) == 0
    assert outbox.sent == []


def test_email_says_until_when_you_can_apply() -> None:
    email = write_email(matches(replace(JOB, text="Applications close on January 8, 2027.")), 0)
    assert "apply by January 8, 2027" in email.text
    assert "apply by January 8, 2027" in email.html


def test_jobs_to_check_come_last_with_the_words() -> None:
    needs = replace(JOB, id="3", company="A first company", text="Fluent in Mandarin")
    email = write_email(matches(needs, JOB), 0)
    assert email.subject == "2 new co-op jobs, 1 to check first"
    for body in (email.text, email.html):
        assert body.index("https://example.com/1") < body.index("A first company")
        assert body.index("Asks for Mandarin") < body.index("Fluent in Mandarin")
        assert "rule you out" not in body


def test_a_job_that_rules_you_out_is_only_counted_until_it_fits(tmp_path: Path) -> None:
    outbox = Outbox()
    log = FileSentLog(tmp_path / "sent.json")
    strict = replace(JOB, id="3", title="Backend Intern", text="Maximum 3 years of experience")
    assert send_new(matches(strict), log, outbox, NOW) == 0
    assert outbox.sent == []
    assert send_new(matches(strict, JOB), log, outbox, NOW) == 1
    for body in (outbox.sent[0].text, outbox.sent[0].html):
        assert "Backend Intern" not in body
        assert "1 open job rules you out and is not in this email." in body
    changed = matches(strict, JOB, me=replace(ME, years_of_experience=3))
    assert send_new(changed, log, outbox, NOW) == 1
    assert "Backend Intern" in outbox.sent[1].text


def test_posting_cannot_put_its_own_html_or_script_link_in_the_email() -> None:
    evil = replace(
        JOB,
        title='<img src=x onerror="alert(1)"> Software Intern',
        company="<b>Evil</b>",
        locations=("<script>Ottawa, ON",),
        url="javascript:alert(1)",
        text="Maximum 3 years of experience <a href='https://evil.example'>click</a>",
    )
    html = write_email(matches(evil), 0).html
    assert "<img" not in html
    assert "<script" not in html
    assert "<b>" not in html
    assert "<a " not in html
    assert "javascript:" not in html


def test_quote_in_a_link_cannot_end_the_attribute() -> None:
    html = write_email(matches(replace(JOB, url='https://example.com/"onmouseover="x')), 0).html
    assert 'onmouseover="x' not in html


SKILLED = replace(ME, skills=("Python", "React", "Java", "Docker", "SQL"), resumes=(("software", "SWE"),))
STRONG = replace(
    JOB, id="5", title="Python Developer Intern", text="Python, React, Java, Docker, SQL and Kafka"
)


def test_the_best_fit_comes_first_with_what_you_have_and_the_resume() -> None:
    weak = replace(JOB, id="6", company="A first company", title="Software Intern", text="SAP and Kafka")
    email = write_email(matches(weak, STRONG, me=SKILLED), 0)
    assert email.subject == "2 new co-op jobs, 1 strong fit"
    for body in (email.text, email.html):
        assert body.index("Python Developer Intern") < body.index("A first company")
        assert "You have: Python, React, Java, Docker, SQL" in body
        assert "Not on your list:" in body
        assert "Send: SWE resume" in body
    assert "STRONG FIT (1)" in email.text
    assert "LONG SHOTS (1)" in email.text


def test_a_job_that_was_sent_from_a_list_is_not_sent_again_from_the_company(tmp_path: Path) -> None:
    listed = replace(
        STRONG,
        source=Source.GITHUB,
        id="g",
        text="",
        url="https://jobs.lever.co/x/5",
        employment_type="internship",
    )
    own = replace(STRONG, url="https://jobs.lever.co/x/5")
    log, outbox = FileSentLog(tmp_path / "sent.json"), Outbox()
    assert send_new(matches(listed, me=SKILLED), log, outbox, NOW) == 1
    assert send_new(matches(listed, own, me=SKILLED), log, outbox, NOW) == 0


def test_a_very_long_email_ends_with_the_number_of_the_other_jobs() -> None:
    many = [
        replace(STRONG, id=str(n), title=f"Python Developer Intern, team {n}") for n in range(MOST_JOBS + 3)
    ]
    email = write_email(matches(*many, me=SKILLED), 0)
    assert email.subject.startswith("43 new co-op jobs, 43 strong fits")
    assert email.text.count("https://example.com/1") == MOST_JOBS
    assert "The web app has 3 more new jobs, which fit less well." in email.text


TODAY = date(2026, 12, 29)
GONE = Change("CLOSED#1", "Example: Robotics Intern", "https://example.com/9", "is no longer listed")


def morning_email(found: list[Match], log: FileSentLog, applied: frozenset[str] = frozenset()) -> Email:
    outbox = Outbox()
    send_new(found, log, outbox, NOW, applied=applied, morning=TODAY)
    (email,) = outbox.sent
    return email


def test_the_morning_email_is_sent_once_a_day_even_with_no_job(tmp_path: Path) -> None:
    log, outbox = FileSentLog(tmp_path / "sent.json"), Outbox()
    for day in (TODAY, TODAY, TODAY + timedelta(days=1)):
        send_new([], log, outbox, NOW, morning=day)
    assert [email.subject for email in outbox.sent] == [
        "0 open co-op jobs, 0 new (December 29)",
        "0 open co-op jobs, 0 new (December 30)",
    ]


def test_the_morning_email_has_every_open_job_once_in_its_first_group(tmp_path: Path) -> None:
    log = FileSentLog(tmp_path / "sent.json")
    far = ("Toronto, ON, CA, Canada",)
    soon = replace(JOB, id="a", title="Soon Developer", text="Applications close on January 2, 2027.")
    energy = replace(STRONG, id="c", company="Hydro Ottawa", title="Grid Developer", locations=far)
    near = replace(STRONG, id="b", title="Near Developer", company="Shell")
    strong = replace(STRONG, id="d", title="Strong Python Developer", locations=far)
    weak = replace(JOB, id="e", title="Weak Developer", text="SAP and Kafka", locations=far)
    old = [
        replace(match, reading=replace(match.reading, first_seen=NOW - timedelta(days=3)))
        for match in matches(weak, strong, energy, near, soon, me=SKILLED)
    ]
    send_new(old, log, Outbox(), NOW)
    new = matches(replace(JOB, id="f", title="New Developer"), me=SKILLED)
    email = morning_email([*old, *new], log)
    assert email.subject == "6 open co-op jobs, 1 new (December 29)"
    order = ["NEW SINCE YESTERDAY (1)", "New Developer", "APPLY WITHIN A WEEK (1)", "Soon Developer"]
    order += ["IN AND AROUND OTTAWA (1)", "Near Developer", "ENERGY COMPANIES (1)", "Grid Developer"]
    order += ["STRONG FIT (1)", "Strong Python Developer", "LONG SHOTS (1)", "Weak Developer"]
    assert [email.text.count(words) for words in order] == [1] * len(order)
    assert sorted(order, key=email.text.index) == order
    assert "3 are in or around Ottawa, and 2 are at energy companies." in email.text
    for body in (email.text, email.html):
        assert "Toronto, ON" in body
        assert "CA, Canada" not in body


def test_the_morning_email_leaves_out_what_you_applied_to_also_under_another_name(tmp_path: Path) -> None:
    listed = replace(OTHER, source=Source.GITHUB, text="", employment_type="internship")
    found = matches(JOB, OTHER, listed)
    email = morning_email(found, FileSentLog(tmp_path / "sent.json"), applied=frozenset({listed.key}))
    assert email.subject == "1 open co-op job, 1 new (December 29)"
    assert "Data Engineer Intern" not in email.text
    assert "1 more are not here" not in email.text
    assert "1 more is not here, because you applied or closed it in your tracker." in email.text


def test_a_new_job_in_the_morning_email_is_not_sent_again(tmp_path: Path) -> None:
    log, outbox = FileSentLog(tmp_path / "sent.json"), Outbox()
    morning_email(matches(JOB), log)
    assert send_new(matches(JOB), log, outbox, NOW, morning=TODAY) == 0
    assert outbox.sent == []


def test_a_refused_morning_email_is_tried_again_with_its_changes(tmp_path: Path) -> None:
    log, outbox = FileSentLog(tmp_path / "sent.json"), Outbox()
    with pytest.raises(NotSent):
        send_new(matches(JOB), log, RefusingMailer(), NOW, changes=[GONE], morning=TODAY)
    send_new(matches(JOB), log, outbox, NOW, changes=[GONE], morning=TODAY)
    (email,) = outbox.sent
    assert email.subject == "1 open co-op job, 1 new (December 29)"
    assert email.text.index("JOBS THAT YOU FOLLOW (1)") < email.text.index("NEW SINCE YESTERDAY (1)")


def test_a_change_alone_is_an_email_once(tmp_path: Path) -> None:
    log, outbox = FileSentLog(tmp_path / "sent.json"), Outbox()
    for _ in range(2):
        assert send_new([], log, outbox, NOW, changes=[GONE]) == 0
    (email,) = outbox.sent
    assert email.subject == "Something changed for a co-op job that you follow"
    for body in (email.text, email.html):
        assert "Example: Robotics Intern" in body
        assert "is no longer listed" in body
        assert "https://example.com/9" in body


def test_the_filter_against_the_spam_folder_finds_every_subject(tmp_path: Path) -> None:
    """The filter that docs/deploy.md asks for looks for "co-op" in the subject."""
    log, one, two = FileSentLog(tmp_path / "sent.json"), matches(JOB), matches(JOB, OTHER)
    emails = [write_email(one, 0), write_email(two, 0), write_email([], 0, [GONE]), morning_email([], log)]
    emails.append(write_email([], 0, [GONE, replace(GONE, name="CLOSED#2")]))
    assert all("co-op job" in email.subject for email in emails)


def test_a_posting_cannot_put_html_in_the_morning_email(tmp_path: Path) -> None:
    evil = replace(
        JOB,
        title="<img src=x> Software Intern",
        company="<b>Evil</b>",
        locations=("<script>Ottawa, ON",),
        url="javascript:alert(1)",
    )
    change = Change("CLOSED#2", "<i>Evil</i>", "javascript:alert(2)", "<u>gone</u>")
    outbox = Outbox()
    log = FileSentLog(tmp_path / "sent.json")
    send_new(matches(evil), log, outbox, NOW, changes=[change], morning=TODAY)
    for sign in ("<img", "<b>", "<script", "<i>", "<u>", "<a ", "javascript:"):
        assert sign not in outbox.sent[0].html
