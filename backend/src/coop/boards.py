"""Reads the public job board APIs of Greenhouse, Lever, Ashby, Recruitee and Workable."""

import html
import json
import re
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
    Source.RECRUITEE: "https://{}.recruitee.com/api/offers/",
    Source.WORKABLE: "https://www.workable.com/api/accounts/{}?details=true",
}
# Under which name each service lists the jobs. Lever sends the list alone.
_LISTS = {Source.RECRUITEE: "offers"}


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
        jobs = data if board.source is Source.LEVER else data[_LISTS.get(board.source, "jobs")]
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
        # One company still gives http links, and its website answers on https.
        url=re.sub(r"^http://", "https://", job["absolute_url"]),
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


def _recruitee(board: Board, job: Json) -> Posting:
    places = [_place(place, "city", "state") for place in job.get("locations") or []]
    return Posting(
        source=board.source,
        board=board.token,
        id=str(job["id"]),
        company=board.company,
        title=_clean(job["title"]),
        locations=_unique(places or [job.get("location") or ""]),
        url=job["careers_url"],
        text=html_to_text(f"{job.get('description') or ''}<br>{job.get('requirements') or ''}"),
        # Such as "internship" and "fulltime_permanent".
        employment_type=(job.get("employment_type_code") or "").replace("_", " ") or None,
        department=job.get("department"),
        published_at=_iso_date((job.get("published_at") or "").replace(" UTC", "+00:00")),
        deadline=_last_day(_iso_date((job.get("close_at") or "").replace(" UTC", "+00:00"))),
    )


def _workable(board: Board, job: Json) -> Posting:
    places = [_place(place, "city", "region") for place in job.get("locations") or [job]]
    return Posting(
        source=board.source,
        board=board.token,
        id=job["shortcode"],
        company=board.company,
        title=_clean(job["title"]),
        locations=_unique(places),
        url=job["url"],
        text=html_to_text(job.get("description") or ""),
        employment_type=job.get("employment_type") or None,
        department=job.get("department") or None,
        published_at=_iso_date(f"{job['published_on']}T00:00:00+00:00" if job.get("published_on") else None),
    )


def _place(place: Json, *names: str) -> str:
    """Such as "Markham, Ontario, Canada"."""
    parts = (_clean(place.get(name) or "") for name in (*names, "country"))
    return ", ".join(dict.fromkeys(part for part in parts if part))


_PARSERS: dict[Source, Callable[[Board, Json], Posting]] = {
    Source.GREENHOUSE: _greenhouse,
    Source.LEVER: _lever,
    Source.ASHBY: _ashby,
    Source.RECRUITEE: _recruitee,
    Source.WORKABLE: _workable,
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
