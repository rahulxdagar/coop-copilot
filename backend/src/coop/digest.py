"""The email with new jobs. Each job is sent at most once.

Jobs that rule the person out are counted, but not sent. They are not claimed either, so if an answer in the
profile changes and such a job fits after all, it is in the next email.

Before the email goes out, its jobs are claimed in the sent log. If the program stops between claiming and
sending, those jobs are never sent. They stay "claimed" in the log, so the gap can be seen. The other order,
sending first, could send the same email every hour.

Only if the mail service says for certain that nothing went out are the jobs released, to try again later.
"""

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from html import escape
from itertools import groupby
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from coop.fit import Level
from coop.matches import Match, short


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


def send_new(matches: Iterable[Match], log: SentLog, mailer: Mailer, now: datetime) -> int:
    """Sends the jobs that were never sent before, and returns how many there were."""
    known = log.known()
    claimed: list[Match] = []
    claims: list[str] = []
    ruled_out = 0
    for match in matches:
        if match.has_conflict:
            ruled_out += 1
            continue
        # A company can post one job under several ids, and lists can have it too. All names must be new.
        names = (match.posting.key, f"SAME#{match.posting.fingerprint}", *match.reading.also)
        fresh = [name not in known and log.claim(name, now) for name in names]
        claims += [name for name, is_new in zip(names, fresh, strict=True) if is_new]
        if all(fresh):
            claimed.append(match)
    if claimed:
        try:
            mailer.send(write_email(claimed, ruled_out))
        except NotSent:
            log.release(claims)
            raise
    log.confirm(claims, now)
    return len(claimed)


MOST_JOBS = 40
"""Gmail cuts off long emails. The web app has the rest."""


def write_email(matches: Sequence[Match], ruled_out: int) -> Email:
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
        are = (
            "1 open job rules you out and is"
            if ruled_out == 1
            else f"{ruled_out} open jobs rule you out and are"
        )
        notes.insert(0, f"{are} not in this email. The web app shows which, and the words that do it.")
    return Email(subject, _text(sections, notes), _html(subject, sections, notes))


type _Sections = list[tuple[str, list[Match]]]

_FIT_TITLES = (
    ("Strong fit", Level.STRONG),
    ("Good fit", Level.GOOD),
    ("Long shots", Level.LONG_SHOT),
)

_FOOTER = (
    "Requirements are read by fixed rules and can be wrong. Unknown means that the posting does not say, "
    "or that the rules missed it. Read the posting before you apply."
)


def _text(sections: _Sections, notes: list[str]) -> str:
    lines: list[str] = []
    for title, matches in sections:
        lines += [f"{title.upper()} ({len(matches)})", ""]
        for match in matches:
            lines += [describe(match), ""]
    return "\n".join([*lines, *notes, ""])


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


def _html(subject: str, sections: _Sections, notes: list[str]) -> str:
    body = []
    for title, matches in sections:
        body.append(f'<h2 style="font-size:18px;margin:28px 0 4px">{escape(title)} ({len(matches)})</h2>')
        for company, group in groupby(matches, key=lambda match: match.posting.company):
            body.append(
                f'<p style="margin:20px 0 0;font-size:13px;font-weight:bold;{_GREY}">{escape(company)}</p>'
            )
            body += [_html_job(match) for match in group]
    small = f"margin:16px 0 0;font-size:13px;{_GREY}"
    body += [f'<p style="{small}">{escape(note)}</p>' for note in notes]
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{escape(subject)}</title></head>'
        '<body style="margin:0;background:#ffffff">'
        '<div style="max-width:640px;margin:0 auto;padding:16px;'
        'font:16px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1c2128">'
        + "\n".join(body)
        + "</div></body></html>"
    )


def _html_job(match: Match) -> str:
    """Postings are written by strangers, so every part of them is escaped."""
    title = escape(match.posting.title)
    if urlsplit(match.posting.url).scheme == "https":
        title = f'<a href="{escape(match.posting.url)}" style="color:#0b57d0">{title}</a>'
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
