"""The samples are real answers from the end of December 2026, cut to two short postings each."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from coop import http
from coop.boards import board_url, fetch_board, parse_board
from coop.http import FetchError, Response
from coop.models import Board, Posting, Source

SAMPLES = Path(__file__).parent / "samples"


def parse(source: Source) -> tuple[Posting, ...]:
    body = (SAMPLES / f"{source}.json").read_bytes()
    return parse_board(Board(source, "example", "Example"), body)


def parse_jobs(jobs: object) -> tuple[Posting, ...]:
    return parse_board(Board(Source.GREENHOUSE, "example", "Example"), json.dumps({"jobs": jobs}).encode())


def test_greenhouse_posting() -> None:
    canada, usa = parse(Source.GREENHOUSE)
    assert canada.id == "5259347007"
    assert canada.company == "Example"
    assert canada.title == "AI Software Intern (Canada)"
    assert canada.locations == ("Toronto, Ontario, Canada",)
    assert canada.url == "https://job-boards.greenhouse.io/tenstorrentuniversity/jobs/5259347007"
    assert canada.published_at is not None
    assert canada.published_at.isoformat() == "2026-10-08T03:48:27-04:00"
    assert usa.locations == ("Austin, Texas, United States", "Santa Clara, California, United States")


def test_greenhouse_text_has_no_markup_left() -> None:
    text = parse(Source.GREENHOUSE)[0].text
    assert text.startswith("Tenstorrent is leading the industry")
    assert "<" not in text
    assert "&lt;" not in text


def test_lever_posting() -> None:
    intern = parse(Source.LEVER)[1]
    assert intern.title.startswith("Guidance, Navigation and Control (GNC) Software Intern")
    assert intern.locations == ("Toronto, Ontario, Canada",)
    assert intern.employment_type == "Intern/Co-op"
    assert intern.published_at is not None
    assert intern.published_at.date().isoformat() == "2026-12-23"


def test_lever_text_includes_the_requirements_list() -> None:
    lines = parse(Source.LEVER)[1].text.split("\n")
    assert lines[lines.index("Requirements") + 1].startswith("Currently pursuing a degree in Computer")


def test_ashby_posting_gets_its_country_from_the_address() -> None:
    intern = parse(Source.ASHBY)[0]
    assert intern.title == "Machine Learning Research Intern"
    assert intern.locations == ("Hub - Toronto, Canada", "Hub - New York, United States")
    assert intern.employment_type == "Intern"


def test_recruitee_posting() -> None:
    intern = parse(Source.RECRUITEE)[0]
    assert intern.title == "Intern Engineer - ML Infrastructure"
    assert intern.locations == ("Waterloo, Ontario, Canada",)
    assert intern.url == "https://huaweicanada.recruitee.com/o/intern-engineer-ml-infrastructure"
    assert intern.employment_type == "internship"
    assert intern.published_at is not None
    assert intern.published_at.isoformat() == "2026-12-11T14:02:43+00:00"
    assert intern.text.startswith(
        "Huawei Canada has an immediate 4-8 month internship opening for an Engineer."
    )
    assert "About the ideal candidate:" in intern.text  # The requirements are in a field of their own.


def test_workable_posting() -> None:
    canada, usa = parse(Source.WORKABLE)
    assert canada.id == "2FB6A93BF6"
    assert canada.title == "Software Engineer Internship - Winter 2027"
    assert canada.locations == ("Vancouver, British Columbia, Canada",)
    assert canada.url == "https://apply.workable.com/j/2FB6A93BF6"
    assert canada.published_at is not None
    assert canada.published_at.date() == date(2026, 11, 4)
    assert usa.locations == ("Mountain View, California, United States",)


def test_freehire_posting() -> None:
    first, second = parse(Source.FREEHIRE)
    assert first.key == "JOB#freehire#ca#software-developer-intern-devops-may-2027-12-months-soti-2s6yk2mr"
    assert (first.company, second.company) == ("SOTI", "soti")  # From "soti.wd3.myworkdayjobs.com/...".
    assert first.locations == ("Mississauga, Canada – Meadowvale Office (HQ)",)
    assert first.url.startswith("https://freehire.me/api/v1/go/")
    assert first.employment_type is None
    assert first.origin is not None
    assert first.origin.endswith("_R10826-1")
    lines = first.text.split("\n")
    assert "Start Date: May 2027" in lines  # It was "*Start Date: May 2027*".
    assert "* Basic knowledge of Software Development Life Cycle concepts" in lines
    assert not any(line.startswith("---") for line in lines)


def test_freehire_reads_every_page_and_a_job_on_two_pages_once(monkeypatch: pytest.MonkeyPatch) -> None:
    [first, second] = json.loads((SAMPLES / "freehire.json").read_text())["data"]
    pages = [[first] * 100, [first, second]]
    asked: list[str] = []

    def get(url: str) -> Response:
        asked.append(url)
        body = {"data": pages[len(asked) - 1], "meta": {"total": 102}}
        return Response(json.dumps(body).encode(), None)

    monkeypatch.setattr(http, "get", get)
    monkeypatch.setattr("time.sleep", lambda _: None)
    result = fetch_board(Board(Source.FREEHIRE, "seniority=intern", "Freehire"))
    assert result.postings is not None
    assert len(result.postings) == 2
    assert [url.split("&", 2)[-1] for url in asked] == [
        "seniority=intern&limit=100&offset=0",
        "seniority=intern&limit=100&offset=100",
    ]


def github(
    *jobs: dict[str, object], name: str = "SimplifyJobs/Summer2027-Internships"
) -> tuple[Posting, ...]:
    return parse_board(Board(Source.GITHUB, name, "SimplifyJobs"), json.dumps(jobs).encode())


def test_github_lists() -> None:
    simplify, vansh = github(*json.loads((SAMPLES / "github.json").read_text()))
    assert (simplify.company, simplify.title) == ("NVIDIA", "Software Engineering Intern")
    assert simplify.locations == ("Canada", "Santa Clara, CA")
    assert simplify.terms == ("Summer 2027",)
    assert simplify.degrees == ("Bachelor's", "Master's", "PhD")
    assert (simplify.text, simplify.employment_type) == ("", "internship")
    assert vansh.terms == ("Summer 2027",)  # It only says "Summer". The year is in the name of the list.
    assert vansh.degrees == ()


def test_closed_and_forgotten_jobs_of_a_list_are_left_out() -> None:
    job = json.loads((SAMPLES / "github.json").read_text())[0]
    forgotten = datetime(2025, 8, 19, tzinfo=UTC).timestamp()
    assert (
        github(job | {"active": False}, job | {"is_visible": False}, job | {"date_posted": forgotten}) == ()
    )


def test_unlisted_ashby_posting_is_left_out() -> None:
    data = json.loads((SAMPLES / "ashby.json").read_text())
    data["jobs"][0]["isListed"] = False
    postings = parse_board(Board(Source.ASHBY, "example", "Example"), json.dumps(data).encode())
    assert [posting.title for posting in postings] == ["Staff Product Designer, Go"]


def test_posting_without_a_location_name_does_not_break_the_board() -> None:
    # Later's board had two of these on 2026-12-29.
    job = {"id": 1, "title": "Intern", "location": {"name": None}, "absolute_url": "https://example.com"}
    assert parse_jobs([job])[0].locations == ()


@pytest.mark.parametrize("body", [b"<html>Sorry</html>", b'{"error": "busy"}', b"[]", b'{"jobs": [{}]}'])
def test_unexpected_answer_fails_the_whole_board(body: bytes) -> None:
    with pytest.raises(FetchError, match="unexpected answer"):
        parse_board(Board(Source.GREENHOUSE, "example", "Example"), body)


def test_board_name_cannot_change_the_address() -> None:
    url = board_url(Board(Source.ASHBY, "Superhuman Platform Inc/../x?y", "Superhuman"))
    assert url == "https://api.ashbyhq.com/posting-api/job-board/Superhuman%20Platform%20Inc%2F..%2Fx%3Fy"


@pytest.mark.parametrize(
    ("field", "last_day"),
    [
        ("2027-01-01T03:00:00-05:00", date(2026, 12, 31)),  # midnight in California
        ("2027-01-15T23:59:00-05:00", date(2027, 1, 15)),
        ("2027-02-12T10:22:42-05:00", date(2027, 2, 12)),
        (None, None),
    ],
)
def test_greenhouse_deadline_is_the_last_day_to_apply(field: str | None, last_day: date | None) -> None:
    job = {"id": 1, "title": "Intern", "absolute_url": "https://x.test", "application_deadline": field}
    [posting] = parse_jobs([job])
    assert posting.deadline == last_day
