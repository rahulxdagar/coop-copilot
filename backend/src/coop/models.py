"""The one shape every job board is converted to."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class Source(StrEnum):
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
    RECRUITEE = "recruitee"
    WORKABLE = "workable"


@dataclass(frozen=True, slots=True)
class Board:
    """One company's job board on one of these services."""

    source: Source
    token: str
    company: str


@dataclass(frozen=True, slots=True)
class Posting:
    source: Source
    board: str
    id: str
    company: str
    title: str
    locations: tuple[str, ...]
    url: str
    text: str
    """The description as plain text. Untrusted: it comes from the company, not from us."""
    employment_type: str | None = None
    department: str | None = None
    published_at: datetime | None = None
    deadline: date | None = None
    """The last day to apply, if the board has a field for it. Most boards do not."""

    @property
    def key(self) -> str:
        """The same posting always has the same key, so it can be recognized on the next fetch."""
        return f"JOB#{self.source}#{self.board}#{self.id}"

    @property
    def content_hash(self) -> str:
        """Changes only when something an applicant would care about changes.

        The publish date is left out, because some boards bump it without editing the posting.
        """
        content = [
            self.title,
            sorted(self.locations),
            self.url,
            self.text,
            self.employment_type,
            self.department,
        ]
        if self.deadline:
            content.append(self.deadline.isoformat())
        return hashlib.sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()

    @property
    def fingerprint(self) -> str:
        """The same for one job posted twice under different ids, for example once per city."""
        content = [self.company, self.title.casefold(), self.text]
        return hashlib.sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()
