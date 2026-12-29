"""Writes the jobs and what they ask as one JSON file.

The web app reads this file. It holds everything needed to keep using the app without AWS.
"""

import json
from collections.abc import Iterable
from dataclasses import fields
from datetime import date, datetime
from typing import Any

from coop.facts import Fact, Facts
from coop.matches import is_software
from coop.profile import Profile
from coop.rules import extract
from coop.tracking import Tracked


def export(jobs: Iterable[Tracked], profile: Profile | None, now: datetime, *, sample: bool = False) -> str:
    content = {
        "made_at": now.isoformat(timespec="seconds"),
        "sample": sample,
        "profile": profile_as_json(profile) if profile else None,
        "jobs": sorted(map(_job, jobs), key=lambda job: (job["company"].casefold(), job["title"], job["id"])),
    }
    return json.dumps(content, ensure_ascii=False, indent=1) + "\n"


def _job(job: Tracked) -> dict[str, Any]:
    posting = job.posting
    return {
        "id": posting.key,
        "company": posting.company,
        "title": posting.title,
        "locations": posting.locations,
        "url": posting.url,
        "published": posting.published_at.date().isoformat() if posting.published_at else None,
        "first_seen": job.first_seen.date().isoformat(),
        "software": is_software(posting),
        "text": posting.text,
        "facts": facts_as_json(extract(posting)),
    }


def facts_as_json(facts: Facts) -> dict[str, Any]:
    return {field.name: _fact(getattr(facts, field.name)) for field in fields(facts)}


def _fact(fact: Fact[Any]) -> dict[str, Any]:
    return {"status": fact.status, "value": _plain(fact.value), "quotes": fact.quotes}


def profile_as_json(profile: Profile) -> dict[str, Any]:
    return {field.name: _plain(getattr(profile, field.name)) for field in fields(profile)}


def _plain(value: Any) -> Any:
    """Named tuples such as Months become objects with names, not lists."""
    if hasattr(value, "_asdict"):
        return {name: _plain(part) for name, part in value._asdict().items()}
    if isinstance(value, date):
        return value.isoformat()
    return value
