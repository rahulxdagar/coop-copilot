"""Reads the public job board APIs of Greenhouse, Lever, Ashby, Recruitee and Workable.

And two kinds of lists with the jobs of many companies: Freehire, and lists that students keep on GitHub.
"""

import html
import json
import re
import time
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
    Source.FREEHIRE: "https://freehire.me/api/v1/agent/jobs/search?countries=ca&description_format=text&{}",
    Source.GITHUB: "https://raw.githubusercontent.com/{}/dev/.github/scripts/listings.json",
}
# Under which name each service lists the jobs. Some send the list alone.
_LISTS = {Source.RECRUITEE: "offers", Source.FREEHIRE: "data"}
_ONLY_A_LIST = (Source.LEVER, Source.GITHUB)

_PAGE = 100
"""The most jobs that Freehire sends at once."""
_MOST_PAGES = 60
_PAGE_PAUSE = 0.6
"""Freehire allows two pages a second."""


@dataclass(frozen=True, slots=True)
class BoardResult:
    postings: tuple[Posting, ...] | None
    """None means the board has not changed since the ETag we sent."""
    etag: str | None


def board_url(board: Board) -> str:
    # The tokens of these two are part of an address already. They come from companies.json, not from outside.
    safe = {Source.FREEHIRE: "=&,", Source.GITHUB: "/"}.get(board.source, "")
    return _URLS[board.source].format(quote(board.token, safe=safe))


def fetch_board(board: Board, etag: str | None = None) -> BoardResult:
    if board.source is Source.FREEHIRE:
        return BoardResult(postings=_all_pages(board), etag=None)
    response = http.get(board_url(board), etag)
    if response.body is None:
        return BoardResult(postings=None, etag=response.etag)
    return BoardResult(postings=parse_board(board, response.body), etag=response.etag)


def _all_pages(board: Board) -> tuple[Posting, ...]:
    """If one page fails, the whole check fails. Otherwise its jobs would look closed."""
    found: dict[str, Posting] = {}
    for page in range(_MOST_PAGES):
        if page:
            time.sleep(_PAGE_PAUSE)
        body = http.get(f"{board_url(board)}&limit={_PAGE}&offset={page * _PAGE}").body or b""
        # A new job moves the others down, so a job can be on two pages.
        found |= {posting.id: posting for posting in parse_board(board, body)}
        if (page + 1) * _PAGE >= json.loads(body)["meta"]["total"]:
            return tuple(found.values())
    raise FetchError(f"{board.source} has more than {_MOST_PAGES} pages for {board.token}")


def parse_board(board: Board, body: bytes) -> tuple[Posting, ...]:
    """Fails as a whole if the answer has an unexpected shape.

    Skipping the broken postings would make them look closed.
    """
    try:
        data = json.loads(body)
        jobs = data if board.source in _ONLY_A_LIST else data[_LISTS.get(board.source, "jobs")]
        return tuple(_PARSERS[board.source](board, job) for job in jobs if _is_open(board, job))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise FetchError(f"{board.source}/{board.token} sent an unexpected answer: {error!r}") from error


def _is_open(board: Board, job: Json) -> bool:
    """Ashby has isListed, the lists on GitHub have the other fields."""
    if board.source is Source.GITHUB:
        # Nobody looks for the summer of 2027 before 2026, so such a job was forgotten in the list.
        last_year = datetime.fromtimestamp(job["date_posted"], UTC).year < _list_year(board) - 1
        return bool(job["active"] and job.get("is_visible", True) and not last_year)
    return bool(job.get("isListed", True))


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


# "*Duration:* 4 months". The star of a list has a space after it.
_BOLD = re.compile(r"\*(?=\S)([^*\n]+)(?<=\S)\*")


def _freehire(board: Board, job: Json) -> Posting:
    """Its label "internship" is left out, because many normal jobs have it too. The title has to say it."""
    slug = job["public_slug"]
    only_canada = job.get("countries") == ["ca"]
    text = _BOLD.sub(r"\1", (job.get("description") or "").replace("**", ""))
    lines = (_clean(line) for line in text.split("\n"))
    deadline = job.get("application_deadline")
    return Posting(
        source=board.source,
        # Not the token: several searches can find one job, and it must keep its key.
        board="ca",
        id=slug,
        company=_company_name(_clean(job["company"])),
        title=_clean(job["title"]),
        locations=_with_country(_unique([job.get("location") or ""]), "Canada" if only_canada else ""),
        # Freehire asks to use its own link, which leads to the company.
        url=job.get("apply_url") or f"https://freehire.me/jobs/{slug}",
        # Some lines are only dashes, to draw a line.
        text="\n".join(line for line in lines if re.search(r"\w", line)),
        department=job.get("category"),
        published_at=_iso_date(job.get("posted_at")),
        deadline=date.fromisoformat(deadline[:10]) if deadline else None,
        origin=f"{job.get('source')}:{job.get('external_id')}",
    )


def _company_name(name: str) -> str:
    """Some companies are only known by an address: "soti.wd3.myworkdayjobs" or "careers.tdsynnex.com"."""
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+){2,}(/.*)?", name):
        return name
    first, second, *_ = name.split("/")[0].split(".")
    return second if first in ("careers", "career", "jobs", "www") else first


def _github(board: Board, job: Json) -> Posting:
    """These lists have no descriptions, only a link. The year is in the name, such as "Summer2027"."""
    posted = datetime.fromtimestamp(job["date_posted"], UTC)
    terms = [term for term in job.get("terms") or [] if term != "N/A"]
    if (season := job.get("season")) in ("Winter", "Spring", "Summer"):
        terms.append(f"{season} {_list_year(board)}")
    return Posting(
        source=board.source,
        board=board.token,
        id=job["id"],
        company=_clean(job["company_name"]),
        title=_clean(job["title"]),
        locations=_unique(job.get("locations") or []),
        url=re.sub(r"^http://", "https://", job["url"]),
        text="",
        employment_type="internship",
        published_at=posted,
        terms=tuple(terms),
        degrees=tuple(job.get("degrees") or []),
    )


def _list_year(board: Board) -> int:
    match = re.search(r"20\d\d", board.token)
    return int(match[0]) if match else 0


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
    Source.FREEHIRE: _freehire,
    Source.GITHUB: _github,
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
