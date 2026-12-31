"""Runs the collector on this computer, with files in .local/ instead of AWS."""

import argparse
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path

from coop.collect import FolderStore, check_board, open_jobs
from coop.companies import load_boards
from coop.digest import FileSentLog, FolderMailer, describe, send_new
from coop.export import export
from coop.http import FetchError
from coop.matches import match_all, read_all
from coop.models import Posting
from coop.polling import poll_politely
from coop.profile import Profile, load_profile
from coop.tracking import Tracked


def main() -> None:
    parser = argparse.ArgumentParser(prog="coop", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("poll", help="check every board")
    commands.add_parser("jobs", help="list the open jobs, the best fit first")
    commands.add_parser("digest", help="write an email with the software jobs that were not in one before")
    commands.add_parser("export", help="write the open jobs to one file for the web app")
    parser.add_argument("--data", type=Path, default=Path(".local"), help="folder for profile and jobs")
    args = parser.parse_args()

    today = datetime.now().astimezone().date()
    if args.command == "poll":
        poll(args.data / "boards")
    elif args.command == "jobs":
        show_jobs(args.data, today)
    elif args.command == "export":
        write_export(args.data, datetime.now(UTC))
    else:
        write_digest(args.data, today, datetime.now(UTC))


def poll(folder: Path) -> None:
    store = FolderStore(folder)
    results = poll_politely(load_boards(), lambda board: check_board(board, store, datetime.now(UTC)))
    done = [answer for _, answer in results if not isinstance(answer, FetchError)]
    for label in ("new", "changed", "closed"):
        postings = [posting for changes, _ in done for posting in getattr(changes, label)]
        print(f"{len(postings)} {label}")
        _print_postings(postings)
    unchanged = sum(same for _, same in done)
    print(f"{len(done)} of {len(results)} boards answered, {unchanged} of them unchanged since last time")
    for board, answer in results:
        if isinstance(answer, FetchError):
            print(f"  failed: {board.company}: {answer}")


def show_jobs(data: Path, today: date) -> None:
    jobs = _open_jobs(data)
    matches = match_all(read_all(jobs), _profile(data), today)
    fits = [match for match in matches if not match.has_conflict]
    print(f"{len(jobs)} open, {len(matches)} of them different jobs in software, data or AI")
    print('"Unknown" means that the posting does not say, or that the rules missed it.')
    print(f"\n=== {len(fits)} with no conflict found ===\n")
    print("\n".join(map(describe, fits)))
    if len(fits) < len(matches):
        print(f"\n=== {len(matches) - len(fits)} with a conflict ===\n")
        print("\n".join(map(describe, matches[len(fits) :])))


def write_digest(data: Path, today: date, now: datetime) -> None:
    readings = read_all(_open_jobs(data))
    mailer = FolderMailer(data / "outbox", now)
    count = send_new(match_all(readings, _profile(data), today), FileSentLog(data / "sent.json"), mailer, now)
    print(f"{count} new, email written to {mailer.page}" if count else "Nothing new, so no email")


def write_export(data: Path, now: datetime) -> None:
    jobs = read_all(_open_jobs(data))
    file = data / "web.json"
    file.write_text(export(jobs, _profile(data), now), encoding="utf-8")
    print(f"{len(jobs)} jobs written to {file}")


def _open_jobs(data: Path) -> list[Tracked]:
    return open_jobs(load_boards(), FolderStore(data / "boards"))


def _profile(data: Path) -> Profile | None:
    file = data / "profile.json"
    if file.exists():
        return load_profile(file.read_text(encoding="utf-8"))
    print(f"Copy profile.example.json to {file} and edit it, to see what speaks against each job.\n")
    return None


def _print_postings(postings: Iterable[Posting]) -> None:
    for posting in sorted(postings, key=lambda posting: (posting.company.casefold(), posting.title)):
        print(f"  {posting.company}: {posting.title} ({'; '.join(posting.locations)})\n    {posting.url}")
