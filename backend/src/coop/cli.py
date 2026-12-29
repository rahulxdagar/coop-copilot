"""Runs the collector on this computer, with files in .local/ instead of AWS."""

import argparse
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import quote

from coop.boards import fetch_board
from coop.companies import load_boards
from coop.digest import FileSentLog, FolderMailer, describe, send_new
from coop.export import export
from coop.http import FetchError
from coop.matches import is_software, match_all
from coop.models import Board, Posting
from coop.polling import poll_politely
from coop.profile import Profile, load_profile
from coop.tracking import Changes, Snapshot, Tracked, compare, from_json, to_json


def main() -> None:
    parser = argparse.ArgumentParser(prog="coop", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("poll", help="check every board")
    jobs = commands.add_parser("jobs", help="list the open jobs")
    jobs.add_argument("--all", action="store_true", help="also list jobs that are not in software")
    commands.add_parser("digest", help="write an email with the software jobs that were not in one before")
    commands.add_parser("export", help="write the open jobs to one file for the web app")
    parser.add_argument("--data", type=Path, default=Path(".local"), help="folder for profile and jobs")
    args = parser.parse_args()

    today = datetime.now().astimezone().date()
    if args.command == "poll":
        poll(args.data / "boards")
    elif args.command == "jobs":
        show_jobs(args.data, today, everything=args.all)
    elif args.command == "export":
        write_export(args.data, datetime.now(UTC))
    else:
        write_digest(args.data, today, datetime.now(UTC))


def poll(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)

    def visit(board: Board) -> tuple[Changes, bool]:
        file = _file(folder, board)
        previous = from_json(file.read_text(encoding="utf-8")) if file.exists() else Snapshot()
        result = fetch_board(board, previous.usable_etag)
        changes = compare(previous, result, datetime.now(UTC))
        # Written under another name first, so stopping halfway never leaves half a file.
        draft = file.with_suffix(".tmp")
        draft.write_text(to_json(changes.snapshot), encoding="utf-8")
        draft.replace(file)
        return changes, result.postings is None

    results = poll_politely(load_boards(), visit)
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


def show_jobs(data: Path, today: date, *, everything: bool = False) -> None:
    postings = _open_postings(data)
    shown = [posting for posting in postings if everything or is_software(posting)]
    matches = match_all(shown, _profile(data), today)
    fits = [match for match in matches if not match.has_conflict]
    print(f"{len(postings)} open, {len(postings) - len(shown)} hidden because they are not in software")
    print('"Unknown" means that the posting does not say, or that the rules missed it.')
    print(f"\n=== {len(fits)} with no conflict found ===\n")
    print("\n".join(map(describe, fits)))
    if len(fits) < len(matches):
        print(f"\n=== {len(matches) - len(fits)} with a conflict ===\n")
        print("\n".join(map(describe, matches[len(fits) :])))


def write_digest(data: Path, today: date, now: datetime) -> None:
    postings = [posting for posting in _open_postings(data) if is_software(posting)]
    mailer = FolderMailer(data / "outbox", now)
    count = send_new(match_all(postings, _profile(data), today), FileSentLog(data / "sent.json"), mailer, now)
    print(f"{count} new, email written to {mailer.page}" if count else "Nothing new, so no email")


def write_export(data: Path, now: datetime) -> None:
    jobs = _open_jobs(data)
    file = data / "web.json"
    file.write_text(export(jobs, _profile(data), now), encoding="utf-8")
    print(f"{len(jobs)} jobs written to {file}")


def _open_postings(data: Path) -> list[Posting]:
    return [job.posting for job in _open_jobs(data)]


def _open_jobs(data: Path) -> list[Tracked]:
    snapshots = [from_json(file.read_text(encoding="utf-8")) for file in (data / "boards").glob("*.json")]
    # A job that was missing last time is probably closed, even if it is not confirmed yet.
    return [job for snapshot in snapshots for job in snapshot.jobs.values() if job.misses == 0]


def _profile(data: Path) -> Profile | None:
    file = data / "profile.json"
    if file.exists():
        return load_profile(file.read_text(encoding="utf-8"))
    print(f"Copy profile.example.json to {file} and edit it, to see what speaks against each job.\n")
    return None


def _print_postings(postings: Iterable[Posting]) -> None:
    for posting in sorted(postings, key=lambda posting: (posting.company.casefold(), posting.title)):
        print(f"  {posting.company}: {posting.title} ({'; '.join(posting.locations)})\n    {posting.url}")


def _file(folder: Path, board: Board) -> Path:
    return folder / f"{board.source}-{quote(board.token, safe='')}.json"
