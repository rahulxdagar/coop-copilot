import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import make_samples
import pytest

from coop.export import export
from coop.fit import Level
from coop.matches import read_all
from coop.models import Posting, Source
from coop.tracking import Tracked

NOW = datetime(2026, 12, 29, 14, tzinfo=UTC)


def test_a_job_is_exported_with_its_facts_and_exact_words() -> None:
    text = "Duration: 4 to 8 months\nStarting in May 2027"
    posting = Posting(Source.LEVER, "b", "1", "Example", "Python Intern", ("Ottawa",), "https://x.test", text)
    data = json.loads(export(read_all([Tracked(posting, NOW)]), make_samples.VISITOR, NOW))
    [job] = data["jobs"]
    assert (data["made_at"], data["sample"]) == ("2026-12-29T14:00:00+00:00", False)
    assert data["profile"]["graduation"] == {"year": 2028, "month": 4}
    assert data["profile"]["resumes"] == {"software": "Software", "data": "Data", "ai": "AI"}
    assert (job["id"], job["also"], job["published"]) == ("JOB#lever#b#1", [], None)
    assert job["skills"] == [{"name": "Python", "kind": "any", "in_title": True, "words": "Python"}]
    assert job["first_seen"] == "2026-12-29"
    assert job["facts"]["term_length"] == {
        "status": "found",
        "value": {"minimum": 4, "maximum": 8},
        "quotes": ["Duration: 4 to 8 months"],
    }
    assert job["facts"]["start"]["value"] == {"year": 2027, "month": 5, "season": None}
    assert job["facts"]["school"] == {"status": "unknown", "value": None, "quotes": []}


@pytest.mark.parametrize(
    ("file", "make"),
    [
        (make_samples.JOBS_FILE, make_samples.jobs),
        (make_samples.CASES_FILE, make_samples.cases),
    ],
)
def test_sample_files_are_up_to_date(file: Path, make: Callable[[], str]) -> None:
    assert file.read_text(encoding="utf-8") == make(), "run: uv run python scripts/make_samples.py"


def test_every_quote_is_in_its_posting() -> None:
    for job in json.loads(make_samples.jobs())["jobs"]:
        for fact in job["facts"].values():
            assert all(quote in job["text"] or quote in job["title"] for quote in fact["quotes"])


def test_every_skill_is_in_its_posting() -> None:
    for job in json.loads(make_samples.jobs())["jobs"]:
        for skill in job["skills"]:
            assert skill["words"] in job["title" if skill["in_title"] else "text"]


def test_the_cases_cover_every_level_of_fit() -> None:
    fits = [fit for case in json.loads(make_samples.cases())["postings"] for fit in case["fits"]]
    assert None in fits
    assert {fit["level"] for fit in fits if fit} == set(Level)
    assert {fit["kind"] for fit in fits if fit} == {"software", "data", "ai"}


def test_the_cases_cover_every_kind_of_flag() -> None:
    cases = json.loads(make_samples.cases())["postings"]
    messages = [flag["message"] for case in cases for flags in case["flags"] for flag in flags]
    starts = (
        "Only for students of", "Asks for PhD students", "Asks for a PhD degree", "Asks for at most",
        "Asks for at least", "Asks for 1 to 2", "Only the title was read", "The deadline was", "Wants graduation", "Lasts", "Started already", "You must return to school",
        "Only for citizens", "Export rules", "No sponsorship", "Paid by a program", "Says something about degrees",
        "Asks for experience that", "Only for students in a certain year", "Starts in", "Spring can mean", "Starts right away",
        "They want somebody soon", "Asks for French", "You may need French", "Asks for Mandarin",
        "Only for students in a co-op program", "Asks for research papers", "There is no job yet", "Needs a security clearance",
        "Says something about citizenship", "The deadline is not clear", "The length is not clear", "The start is not clear",
    )  # fmt: skip
    assert [start for start in starts if not any(message.startswith(start) for message in messages)] == []
