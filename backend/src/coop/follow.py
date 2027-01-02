"""What happened to the jobs in your tracker: one closed, or there is a new last day to apply."""

from collections.abc import Iterable
from datetime import date
from typing import Any

from coop.digest import Change
from coop.matches import Reading
from coop.merge import find_again
from coop.models import Posting, Source
from coop.profile import describe_day
from coop.tracking import Tracked

_WAITING = ("saved", "applied", "interview")


def applied_to(applications: Iterable[dict[str, Any]]) -> frozenset[str]:
    """The ids of the jobs for which you did something already."""
    return frozenset(str(one.get("id")) for one in applications if one.get("stage") != "saved")


def changes(
    applications: Iterable[dict[str, Any]], jobs: list[Tracked], readings: list[Reading]
) -> list[Change]:
    """Compares the copies in the tracker with the jobs of today.

    "jobs" has to include those that were missed once, because one mistake of a board closes nothing.
    """
    ids = {job.posting.key for job in jobs}
    deadlines = {
        key: reading.facts.deadline.value
        for reading in readings
        for key in (reading.posting.key, *reading.also)
    }
    found = []
    for one in applications:
        # A job that you added yourself has no posting, so there is nothing to compare.
        if one.get("stage") not in _WAITING or not one.get("posting"):
            continue
        try:
            copy = _posting(one)
            old = (one["posting"]["facts"]["deadline"] or {}).get("value")
        except KeyError, TypeError, ValueError:
            continue  # Written by another version of the web app. That is no reason to send no email.
        job, key = f"{one['company']}: {one['title']}", copy.key
        if key not in ids:
            again = find_again(copy, jobs)
            if again is None:
                closed = Change(
                    f"CLOSED#{one['id']}", job, copy.url, "is no longer listed, so it probably closed"
                )
                found.append(closed)
                continue
            key = again.posting.key
        new = deadlines.get(key)
        if one["stage"] == "saved" and new and new.isoformat() != old:
            was = f", it was {describe_day(date.fromisoformat(old))}" if old else ""
            found.append(
                Change(f"DEADLINE#{one['id']}#{new}", job, copy.url, f"apply by {describe_day(new)}{was}")
            )
    return found


def _posting(application: dict[str, Any]) -> Posting:
    """The id is "JOB#<source>#<board>#<id>"."""
    job = application["posting"]
    _, source, board, name = job["id"].split("#", 3)
    return Posting(
        Source(source),
        board,
        name,
        job["company"],
        job["title"],
        tuple(job["locations"]),
        job["url"],
        job["text"],
        # The link in the tracker can be another one, with the number that the company gave the job.
        origin=application.get("url") or None,
    )
