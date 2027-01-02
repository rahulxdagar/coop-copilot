"""The emails: one every morning with all open jobs, and one in between when something changed.

Each job is new at most once. The morning email has the new jobs too, so there are never two in one hour.

Jobs that rule the person out are counted, but not sent. They are not claimed either, so if an answer in the
profile changes and such a job fits after all, it is in the next email.

Before the email goes out, its jobs are claimed in the sent log. If the program stops between claiming and
sending, that email is never sent, and its jobs wait for the next morning. They stay "claimed" in the log, so
the gap can be seen. The other order, sending first, could send the same email every hour.

Only if the mail service says for certain that nothing went out are the jobs released, to try again later.
"""

import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from html import escape
from itertools import groupby
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from coop.fit import Level
from coop.interests import HOME, is_energy, is_near_home
from coop.matches import Match, short
from coop.profile import describe_day, describe_months


@dataclass(frozen=True, slots=True)
class Email:
    subject: str
    text: str
    html: str


class SentLog(Protocol):
    def known(self) -> set[str]:
        """Every job that has an entry. Asking once costs much less than a claim for each open job."""

    def claim(self, job: str, now: datetime) -> bool:
        """True for the first caller only, even if two run at the same moment."""

    def confirm(self, jobs: Iterable[str], now: datetime) -> None: ...

    def release(self, jobs: Iterable[str]) -> None:
        """Takes the claims back."""


class NotSent(Exception):
    """The mail service refused the email, so nobody got it."""


class Mailer(Protocol):
    def send(self, email: Email) -> None: ...


@dataclass(frozen=True, slots=True)
class Change:
    """Something that happened to a job that you follow."""

    name: str
    """The same for the same change, so that it is sent once."""
    job: str
    url: str
    message: str


def send_new(
    matches: Iterable[Match],
    log: SentLog,
    mailer: Mailer,
    now: datetime,
    *,
    changes: Iterable[Change] = (),
    applied: frozenset[str] = frozenset(),
    morning: date | None = None,
) -> int:
    """Sends the jobs and changes that were never sent before, and returns how many jobs there were.

    With a day in "morning", the first call for that day sends all open jobs, even if nothing is new. Jobs in
    "applied" are only counted, because there is nothing left to do for them.
    """
    known = log.known()
    claims: list[str] = []

    def claim(name: str) -> bool:
        is_first = name not in known and log.claim(name, now)
        if is_first:
            claims.append(name)
        return is_first

    claimed: list[Match] = []
    others: list[Match] = []
    ruled_out = done = 0
    for match in matches:
        if applied.intersection((match.posting.key, *match.reading.also)):
            done += 1
            continue
        if match.has_conflict:
            ruled_out += 1
            continue
        # A company can post one job under several ids, and lists can have it too. All names must be new.
        names = (match.posting.key, f"SAME#{match.posting.fingerprint}", *match.reading.also)
        is_new = all([claim(name) for name in names])
        (claimed if is_new else others).append(match)
    news = [change for change in changes if claim(change.name)]
    is_morning = morning is not None and claim(f"MORNING#{morning}")
    if claimed or news or is_morning:
        try:
            mailer.send(
                write_morning_email(claimed, others, news, ruled_out, done, now, morning)
                if is_morning and morning
                else write_email(claimed, ruled_out, news)
            )
        except NotSent:
            log.release(claims)
            raise
    log.confirm(claims, now)
    return len(claimed)


MOST_JOBS = 40
"""Gmail cuts off long emails. The web app has the rest."""


def write_email(matches: Sequence[Match], ruled_out: int, changes: Sequence[Change] = ()) -> Email:
    if not matches:
        # "co-op job" is in every subject, because the filter against the spam folder looks for it.
        some = "a co-op job" if len(changes) == 1 else f"{len(changes)} co-op jobs"
        subject = f"Something changed for {some} that you follow"
        return Email(subject, _text([], [], changes), _html(subject, [], [], changes))
    jobs = "1 new co-op job" if len(matches) == 1 else f"{len(matches)} new co-op jobs"
    if any(match.fit for match in matches):
        strong = sum(match.fit is not None and match.fit.level is Level.STRONG for match in matches)
        subject = f"{jobs}, {strong} strong fit{'' if strong == 1 else 's'}" if strong else jobs
        groups = [
            (title, [match for match in matches[:MOST_JOBS] if match.fit and match.fit.level is level])
            for title, level in _FIT_TITLES
        ]
    else:
        check = [match for match in matches if match.flags]
        subject = f"{jobs}, {len(check)} to check first" if check else jobs
        clear = [match for match in matches if not match.flags]
        groups = [("New", clear[:MOST_JOBS])]
        groups.append(("New, but check this first", check[: MOST_JOBS - len(groups[0][1])]))
    sections = [(title, group) for title, group in groups if group]
    notes = [_FOOTER]
    if len(matches) > MOST_JOBS:
        notes.insert(0, f"The web app has {len(matches) - MOST_JOBS} more new jobs, which fit less well.")
    if ruled_out:
        notes.insert(0, _about_ruled_out(ruled_out))
    return Email(subject, _text(sections, notes, changes), _html(subject, sections, notes, changes))


def _about_ruled_out(count: int) -> str:
    are = "1 open job rules you out and is" if count == 1 else f"{count} open jobs rule you out and are"
    return f"{are} not in this email. The web app shows which, and the words that do it."


type _Sections = list[tuple[str, list[Match]]]

_SOON = timedelta(days=7)
_A_DAY = timedelta(days=1)


def write_morning_email(
    new: Sequence[Match],
    others: Sequence[Match],
    changes: Sequence[Change],
    ruled_out: int,
    done: int,
    now: datetime,
    today: date,
) -> Email:
    """Every open job that can fit, one line each, in the first group that it belongs to."""
    left = [*new, *others]
    is_new = {match.posting.key for match in new}
    near = sum(is_near_home(match.posting) for match in left)
    energy = sum(is_energy(match.posting.company) for match in left)

    def since_yesterday(match: Match) -> bool:
        return match.posting.key in is_new or now - match.reading.first_seen < _A_DAY

    def closes_soon(match: Match) -> bool:
        deadline = match.facts.deadline.value
        return deadline is not None and today <= deadline <= today + _SOON

    def has(level: Level) -> Callable[[Match], bool]:
        return lambda match: match.fit is not None and match.fit.level is level

    sections: _Sections = []
    for title, belongs in (
        ("New since yesterday", since_yesterday),
        ("Apply within a week", closes_soon),
        (f"In and around {HOME}", lambda match: is_near_home(match.posting)),
        ("Energy companies", lambda match: is_energy(match.posting.company)),
        *((title, has(level)) for title, level in _FIT_TITLES),
        ("Open", lambda _: True),
    ):
        if group := [match for match in left if belongs(match)]:
            sections.append((title, group))
            left = [match for match in left if not belongs(match)]

    total = len(new) + len(others)
    fresh = len(sections[0][1]) if sections and sections[0][0] == "New since yesterday" else 0
    subject = f"{total} open co-op job{'' if total == 1 else 's'}, {fresh} new ({today:%B} {today.day})"
    about = [
        f"{near} are in or around {HOME}, and {energy} are at energy companies. Each job is here once, in "
        'the first group that it belongs to. "Check" means that something in the posting may rule you out.'
    ]
    if done:
        are, them = ("is", "it") if done == 1 else ("are", "them")
        about.append(f"{done} more {are} not here, because you applied or closed {them} in your tracker.")
    if ruled_out:
        about.append(_about_ruled_out(ruled_out))
    # It comes first, because Gmail cuts off the end of a long email, behind "View entire message".
    return Email(
        subject,
        "\n".join([*about, "", _text(sections, [_FOOTER], changes, line=_one_line)]),
        _html(subject, sections, [_FOOTER], changes, rows=_html_rows, about=about),
    )


def _details(match: Match) -> str:
    """Such as "Ottawa, ON, 4 months, apply by January 8, 2027"."""
    length, deadline = match.facts.term_length.value, match.facts.deadline.value
    places = match.posting.locations
    return ", ".join(
        [
            _city(places[0]) + (f" and {len(places) - 1} more" if len(places) > 1 else "")
            if places
            else "no place",
            *([describe_months(length)] if length else []),
            *([f"apply by {describe_day(deadline)}"] if deadline else []),
            *(["check"] if match.flags else []),
        ]
    )


def _city(place: str) -> str:
    """Every job is in Canada, so "Toronto, ON, CA, Canada" is only longer than "Toronto, ON"."""
    shorter = place.removesuffix(", Canada")
    return shorter if shorter == place else shorter.removesuffix(", CA")


def _one_line(match: Match) -> str:
    posting = match.posting
    return f"{posting.company}: {posting.title} ({_details(match)})\n  {posting.url}"


_FIT_TITLES = (
    ("Strong fit", Level.STRONG),
    ("Good fit", Level.GOOD),
    ("Long shots", Level.LONG_SHOT),
)

_FOOTER = (
    "Requirements are read by fixed rules and can be wrong. Unknown means that the posting does not say, "
    "or that the rules missed it. Read the posting before you apply."
)


def _text(
    sections: _Sections,
    notes: list[str],
    changes: Sequence[Change] = (),
    line: Callable[[Match], str] | None = None,
) -> str:
    lines: list[str] = []
    if changes:
        lines += [f"{_CHANGED.upper()} ({len(changes)})", ""]
        for change in changes:
            lines += [f"{change.job}: {change.message}", f"  {change.url}", ""]
    for title, matches in sections:
        lines += [f"{title.upper()} ({len(matches)})", ""]
        for match in matches:
            lines += [(line or describe)(match), ""]
    return "\n".join([*lines, *notes, ""])


_CHANGED = "Jobs that you follow"


def describe(match: Match) -> str:
    posting = match.posting
    lines = [f"{posting.company}: {posting.title}", f"  {match.summary}"]
    lines += [f"  {line}" for line in _fit_lines(match)]
    for flag in match.flags:
        lines.append(f"  {flag.level.upper()}: {flag.message}")
        lines += [f'    "{short(quote)}"' for quote in flag.quotes]
    return "\n".join([*lines, f"  {posting.url}"])


_MOST_NAMES = 8


def _fit_lines(match: Match) -> list[str]:
    if not match.fit:
        return []

    def names(all_names: Sequence[str]) -> str:
        more = len(all_names) - _MOST_NAMES
        return ", ".join(all_names[:_MOST_NAMES]) + (f" and {more} more" if more > 0 else "")

    lines = []
    if match.fit.have:
        lines.append(f"You have: {names(match.fit.have)}")
    if match.fit.missing:
        lines.append(f"Not on your list: {names(match.fit.missing)}")
    if match.resume:
        lines.append(f"Send: {match.resume} resume")
    return lines


# Mail programs ignore style sheets, so every style is on its element.
_GREY = "color:#5b6470"


def _html(
    subject: str,
    sections: _Sections,
    notes: list[str],
    changes: Sequence[Change] = (),
    rows: Callable[[list[Match]], list[str]] | None = None,
    about: Sequence[str] = (),
) -> str:
    small = f"margin:16px 0 0;font-size:13px;{_GREY}"
    body = [f'<p style="{small}">{escape(line)}</p>' for line in about]
    if changes:
        body.append(_html_title(_CHANGED, len(changes)))
        body += [
            f'<p style="margin:8px 0 0">{_html_link(change.job, change.url)}: {escape(change.message)}</p>'
            for change in changes
        ]
    for title, matches in sections:
        body.append(_html_title(title, len(matches)))
        body += (rows or _html_jobs)(matches)
    body += [f'<p style="{small}">{escape(note)}</p>' for note in notes]
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{escape(subject)}</title></head>'
        '<body style="margin:0;background:#ffffff">'
        '<div style="max-width:640px;margin:0 auto;padding:16px;'
        'font:16px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1c2128">'
        + "\n".join(body)
        + "</div></body></html>"
    )


def _html_title(title: str, count: int) -> str:
    return f'<h2 style="font-size:18px;margin:28px 0 4px">{escape(title)} ({count})</h2>'


def _html_link(title: str, url: str, style: str = ' style="color:#0b57d0"') -> str:
    """Postings are written by strangers, so every part of them is escaped."""
    text = escape(title)
    return f'<a href="{escape(url)}"{style}>{text}</a>' if urlsplit(url).scheme == "https" else text


def _html_rows(matches: list[Match]) -> list[str]:
    """One line for each job, with as few signs as possible, because Gmail cuts off long emails."""
    return [
        '<ul style="margin:8px 0 0;padding-left:18px">',
        *(
            f"<li>{_html_link(match.posting.title, match.posting.url, style='')}<br>"
            f"{escape(match.posting.company)}, {escape(_details(match))}"
            for match in matches
        ),
        "</ul>",
    ]


def _html_jobs(matches: list[Match]) -> list[str]:
    body = []
    for company, group in groupby(matches, key=lambda match: match.posting.company):
        body.append(
            f'<p style="margin:20px 0 0;font-size:13px;font-weight:bold;{_GREY}">{escape(company)}</p>'
        )
        body += [_html_job(match) for match in group]
    return body


def _html_job(match: Match) -> str:
    title = _html_link(match.posting.title, match.posting.url)
    parts = [
        f'<p style="margin:2px 0 0;font-weight:bold">{title}</p>',
        f'<p style="margin:0;font-size:14px;{_GREY}">{escape(match.summary)}</p>',
        *(f'<p style="margin:0;font-size:14px">{escape(line)}</p>' for line in _fit_lines(match)),
    ]
    for flag in match.flags:
        colour = "#b3261e" if flag.level == "conflict" else "#7a4d00"
        parts.append(
            f'<p style="margin:4px 0 0;font-size:14px;color:{colour}">'
            f"{flag.level.capitalize()}: {escape(flag.message)}</p>"
        )
        parts += [_html_quote(quote) for quote in flag.quotes]
    return f'<div style="margin:0 0 16px">{"".join(parts)}</div>'


def _html_quote(quote: str) -> str:
    return (
        '<blockquote style="margin:4px 0;padding-left:10px;border-left:3px solid #d0d7de;'
        f'font-size:14px;{_GREY}">'
        f"{escape(short(quote))}</blockquote>"
    )


class FileSentLog:
    """The sent log for one computer. On AWS this is a DynamoDB table."""

    def __init__(self, file: Path) -> None:
        self._file = file
        self._entries: dict[str, dict[str, str]] = json.loads(file.read_text()) if file.exists() else {}

    def known(self) -> set[str]:
        return set(self._entries)

    def claim(self, job: str, now: datetime) -> bool:
        if job in self._entries:
            return False
        self._entries[job] = {"claimed": now.isoformat()}
        self._save()
        return True

    def confirm(self, jobs: Iterable[str], now: datetime) -> None:
        for job in jobs:
            self._entries[job]["sent"] = now.isoformat()
        self._save()

    def release(self, jobs: Iterable[str]) -> None:
        for job in jobs:
            del self._entries[job]
        self._save()

    def _save(self) -> None:
        draft = self._file.with_suffix(".tmp")
        draft.write_text(json.dumps(self._entries, indent=1), encoding="utf-8")
        draft.replace(self._file)


class FolderMailer:
    """Writes the email to a folder instead of sending it."""

    def __init__(self, folder: Path, now: datetime) -> None:
        self._name = folder / now.strftime("%Y-%m-%d-%H%M%S")

    @property
    def page(self) -> Path:
        return self._name.with_suffix(".html")

    def send(self, email: Email) -> None:
        self._name.parent.mkdir(parents=True, exist_ok=True)
        self._name.with_suffix(".txt").write_text(
            f"Subject: {email.subject}\n\n{email.text}", encoding="utf-8"
        )
        self.page.write_text(email.html, encoding="utf-8")
