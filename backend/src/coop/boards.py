"""Reads the public job board APIs of Greenhouse, Lever and Ashby."""

import html
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import quote

from coop import http
from coop.http import FetchError
from coop.models import Board, Posting, Source
from coop.plaintext import html_to_text

# JSON from outside. Every field is checked or defaulted where it is read.
type Json = dict[str, Any]

_URLS = {
    Source.GREENHOUSE: "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    Source.LEVER: "https://api.lever.co/v0/postings/{}?mode=json",
    Source.ASHBY: "https://api.ashbyhq.com/posting-api/job-board/{}",
}


@dataclass(frozen=True, slots=True)
class BoardResult:
    postings: tuple[Posting, ...] | None
    """None means the board has not changed since the ETag we sent."""
    etag: str | None


def board_url(board: Board) -> str:
    return _URLS[board.source].format(quote(board.token, safe=""))


def fetch_board(board: Board, etag: str | None = None) -> BoardResult:
    response = http.get(board_url(board), etag)
    if response.body is None:
        return BoardResult(postings=None, etag=response.etag)
    return BoardResult(postings=parse_board(board, response.body), etag=response.etag)


def parse_board(board: Board, body: bytes) -> tuple[Posting, ...]:
    """Fails as a whole if the answer has an unexpected shape.

    Skipping the broken postings would make them look closed.
    """
    try:
        data = json.loads(body)
        jobs = data if board.source is Source.LEVER else data["jobs"]
        return tuple(_PARSERS[board.source](board, job) for job in jobs if job.get("isListed", True))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise FetchError(f"{board.source}/{board.token} sent an unexpected answer: {error!r}") from error


def _greenhouse(board: Board, job: Json) -> Posting:
    return Posting(
        source=board.source,
        board=board.token,
        id=str(job["id"]),
        company=board.company,
        title=_clean(job["title"]),
        locations=_unique(((job.get("location") or {}).get("name") or "").split(";")),
        url=job["absolute_url"],
        # Greenhouse escapes the HTML once more, so "<p>" arrives as "&lt;p&gt;".
        text=html_to_text(html.unescape(job.get("content") or "")),
        department=_first(d.get("name") for d in job.get("departments") or []),
        published_at=_iso_date(job.get("first_published")),
        deadline=_last_day(_iso_date(job.get("application_deadline"))),
    )


def _lever(board: Board, job: Json) -> Posting:
    categories = job.get("categories") or {}
    locations = _unique(categories.get("allLocations") or [categories.get("location") or ""])
    # Lever's own plain text leaves out "lists", which is where most requirements are.
    lists = "".join(f"<h3>{part['text']}</h3>{part['content']}" for part in job.get("lists") or [])
    created = job.get("createdAt")
    return Posting(
        source=board.source,
        board=board.token,
        id=job["id"],
        company=board.company,
        title=_clean(job["text"]),
        locations=_with_country(locations, "Canada" if job.get("country") == "CA" else ""),
        url=job["hostedUrl"],
        text=html_to_text(f"{job.get('description') or ''}<br>{lists}<br>{job.get('additional') or ''}"),
        employment_type=categories.get("commitment"),
        department=categories.get("department") or categories.get("team"),
        published_at=datetime.fromtimestamp(created / 1000, UTC) if created else None,
    )


def _ashby(board: Board, job: Json) -> Posting:
    places = [job, *(job.get("secondaryLocations") or [])]
    locations: list[str] = []
    for place in places:
        address = (place.get("address") or {}).get("postalAddress") or {}
        locations += _with_country(
            (_clean(place.get("location") or ""),), address.get("addressCountry") or ""
        )
    return Posting(
        source=board.source,
        board=board.token,
        id=job["id"],
        company=board.company,
        title=_clean(job["title"]),
        locations=_unique(locations),
        url=job["jobUrl"],
        text=html_to_text(job.get("descriptionHtml") or ""),
        employment_type=job.get("employmentType"),
        department=job.get("department") or job.get("team"),
        published_at=_iso_date(job.get("publishedAt")),
    )


_PARSERS: dict[Source, Callable[[Board, Json], Posting]] = {
    Source.GREENHOUSE: _greenhouse,
    Source.LEVER: _lever,
    Source.ASHBY: _ashby,
}


def _with_country(locations: tuple[str, ...], country: str) -> tuple[str, ...]:
    """Adds the country the board gives in a separate field, so "HQ" becomes "HQ, Canada".

    The field describes the main location, which is the first one.
    """
    if not locations:
        return (country,) if country else ()
    if not country or country.casefold() in " ".join(locations).casefold():
        return locations
    return (f"{locations[0]}, {country}".removeprefix(", "), *locations[1:])


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(cleaned for value in values if (cleaned := _clean(value))))


def _clean(value: str) -> str:
    return " ".join(value.split())


def _first(values: Iterable[str | None]) -> str | None:
    return next((value for value in values if value), None)


def _iso_date(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _last_day(deadline: datetime | None) -> date | None:
    """The last day you can still apply.

    "January 1, 3:00 in Toronto" is midnight in California, so the last day is December 31.
    """
    return (deadline - timedelta(hours=6)).date() if deadline else None
