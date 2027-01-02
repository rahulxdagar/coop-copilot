import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from coop.export import export
from coop.follow import applied_to, changes
from coop.matches import read_all
from coop.models import Posting, Source
from coop.tracking import Tracked

NOW = datetime(2027, 1, 2, 13, tzinfo=UTC)
JOB = Posting(
    Source.LEVER,
    "x",
    "1",
    "Example",
    "Software Intern",
    ("Ottawa, ON",),
    "https://example.com/1",
    "Python. Applications close on January 8, 2027.",
)
OTHER = replace(JOB, id="2", title="Data Engineer Intern", url="https://example.com/2")


def followed(posting: Posting, stage: str = "saved") -> dict[str, Any]:
    """An entry of the tracker, with the copy that the web app makes."""
    (copy,) = json.loads(export(read_all([Tracked(posting, NOW)]), None, NOW))["jobs"]
    return {
        "id": copy["id"],
        "stage": stage,
        "company": posting.company,
        "title": posting.title,
        "url": posting.url,
        "posting": copy,
    }


def found(application: dict[str, Any], *postings: Posting, misses: int = 0) -> list[tuple[str, str]]:
    jobs = [Tracked(posting, NOW, misses=misses) for posting in postings]
    readings = read_all(job for job in jobs if job.misses == 0)
    return [(change.name, change.message) for change in changes([application], jobs, readings)]


CLOSED = [("CLOSED#JOB#lever#x#1", "is no longer listed, so it probably closed")]


@pytest.mark.parametrize("stage", ["saved", "applied", "interview"])
def test_a_followed_job_that_is_gone_probably_closed(stage: str) -> None:
    assert found(followed(JOB, stage), OTHER) == CLOSED
    assert found(followed(JOB, stage), JOB, OTHER) == []


@pytest.mark.parametrize("stage", ["offer", "closed"])
def test_nobody_waits_for_a_job_that_is_over(stage: str) -> None:
    assert found(followed(JOB, stage)) == []


def test_a_job_that_was_missed_once_is_not_called_closed() -> None:
    assert found(followed(JOB), JOB, misses=1) == []


def test_a_job_with_a_new_id_is_not_called_closed() -> None:
    assert found(followed(JOB), replace(JOB, id="9", url="https://example.com/9")) == []


def test_a_new_last_day_is_news_for_a_saved_job_only() -> None:
    later = replace(JOB, text="Python. Applications close on January 15, 2027.")
    assert found(followed(JOB), later) == [
        ("DEADLINE#JOB#lever#x#1#2027-01-15", "apply by January 15, 2027, it was January 8, 2027")
    ]
    assert found(followed(replace(JOB, text="Python")), JOB) == [
        ("DEADLINE#JOB#lever#x#1#2027-01-08", "apply by January 8, 2027")
    ]
    assert found(followed(JOB, "applied"), later) == []
    # The posting does not say it any more. That is no new last day.
    assert found(followed(JOB), replace(JOB, text="Python")) == []


def test_an_entry_that_cannot_be_read_stops_nothing() -> None:
    own = {"id": "OWN#1", "stage": "applied", "company": "A", "title": "B", "url": "", "posting": None}
    old = followed(JOB) | {"posting": {"id": "JOB#1"}}
    jobs = [Tracked(OTHER, NOW)]
    assert changes([own, old], jobs, read_all(jobs)) == []


def test_a_saved_job_is_not_applied_to_yet() -> None:
    entries = [followed(JOB), followed(OTHER, "applied")]
    assert applied_to(entries) == {"JOB#lever#x#2"}
