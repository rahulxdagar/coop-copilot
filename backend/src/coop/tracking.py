"""Compares a board with what we saw last time: which jobs are new, changed or closed."""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from importlib.resources import files
from typing import Any

from coop.boards import BoardResult
from coop.filters import is_wanted
from coop.models import Posting, Source

MISSES_TO_CLOSE = 2
"""A job must be missing this many times in a row. One odd answer must not look like a closed job."""


def _rules_version() -> str:
    code = b"".join(files("coop").joinpath(name).read_bytes() for name in _RULE_FILES)
    return hashlib.sha256(code).hexdigest()[:12]


_RULE_FILES = ("boards.py", "filters.py", "plaintext.py")
RULES_VERSION = _rules_version()


@dataclass(frozen=True, slots=True)
class Tracked:
    posting: Posting
    first_seen: datetime
    misses: int = 0
    also: tuple[str, ...] = ()
    """The keys of the same job in other places, see merge.py. Not saved."""


@dataclass(frozen=True, slots=True)
class Snapshot:
    """What we remember about one board."""

    etag: str | None = None
    rules_version: str = RULES_VERSION
    jobs: Mapping[str, Tracked] = field(default_factory=dict)

    @property
    def usable_etag(self) -> str | None:
        """Sending the ETag means "only answer if the board changed".

        If our own rules changed, we need the full answer again: a job the old rules skipped may match now.
        """
        return self.etag if self.rules_version == RULES_VERSION else None


@dataclass(frozen=True, slots=True)
class Changes:
    new: tuple[Posting, ...]
    changed: tuple[Posting, ...]
    closed: tuple[Posting, ...]
    snapshot: Snapshot


def compare(previous: Snapshot, result: BoardResult, now: datetime) -> Changes:
    if result.postings is None:
        # The board is the same as last time, so a job that was missing then is still missing now.
        current = {key: job.posting for key, job in previous.jobs.items() if job.misses == 0}
    else:
        current = {posting.key: posting for posting in result.postings if is_wanted(posting)}

    jobs: dict[str, Tracked] = {}
    new: list[Posting] = []
    changed: list[Posting] = []
    closed: list[Posting] = []

    for key, posting in current.items():
        known = previous.jobs.get(key)
        if known is None:
            new.append(posting)
        elif known.posting.content_hash != posting.content_hash:
            changed.append(posting)
        jobs[key] = Tracked(posting, first_seen=known.first_seen if known else now)

    for key, job in previous.jobs.items():
        if key in current:
            continue
        if job.misses + 1 >= MISSES_TO_CLOSE:
            closed.append(job.posting)
        else:
            jobs[key] = replace(job, misses=job.misses + 1)

    return Changes(tuple(new), tuple(changed), tuple(closed), Snapshot(etag=result.etag, jobs=jobs))


def to_json(snapshot: Snapshot) -> str:
    return json.dumps(asdict(snapshot), default=_encode, ensure_ascii=False, indent=1)


def from_json(text: str) -> Snapshot:
    data = json.loads(text)
    return Snapshot(
        etag=data["etag"],
        rules_version=data["rules_version"],
        jobs={key: _tracked(job) for key, job in data["jobs"].items()},
    )


def _tracked(job: dict[str, Any]) -> Tracked:
    posting = job["posting"]
    published = posting["published_at"]
    return Tracked(
        posting=Posting(
            **posting
            | {
                "source": Source(posting["source"]),
                "locations": tuple(posting["locations"]),
                "published_at": datetime.fromisoformat(published) if published else None,
                # Files from before 2026-12-30 do not have a deadline, and from before 2027 not the last two.
                "deadline": date.fromisoformat(deadline) if (deadline := posting.get("deadline")) else None,
                "terms": tuple(posting.get("terms", ())),
                "degrees": tuple(posting.get("degrees", ())),
            }
        ),
        first_seen=datetime.fromisoformat(job["first_seen"]),
        misses=job["misses"],
    )


def _encode(value: object) -> str:
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"cannot save {type(value).__name__}")
