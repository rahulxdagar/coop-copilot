"""Runs the collector on this computer, with files in .local/ instead of AWS."""

import argparse
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path
from textwrap import shorten
from urllib.parse import quote

from coop.boards import fetch_board
from coop.companies import load_boards
from coop.facts import Facts, Status
from coop.http import FetchError
from coop.models import Board, Posting
from coop.polling import poll_politely
from coop.profile import Flag, Level, Profile, describe_months, describe_start, flags, load_profile
from coop.rules import extract
from coop.topics import Topic, topic
from coop.tracking import Changes, Snapshot, compare, from_json, to_json


def main() -> None:
    parser = argparse.ArgumentParser(prog="coop", description=__doc__)
    parser.add_argument("command", choices=["poll", "jobs"], help="check every board, or list open jobs")
    parser.add_argument("--data", type=Path, default=Path(".local"), help="folder for profile and jobs")
    parser.add_argument("--all", action="store_true", help="also list jobs that are not in software")
    args = parser.parse_args()
    if args.command == "poll":
        poll(args.data / "boards")
    else:
        file = args.data / "profile.json"
        profile = load_profile(file.read_text(encoding="utf-8")) if file.exists() else None
        if not profile:
            print(f"Copy profile.example.json to {file} and edit it, to see what speaks against each job.\n")
        show_jobs(args.data / "boards", profile, datetime.now().astimezone().date(), everything=args.all)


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


def show_jobs(folder: Path, profile: Profile | None, today: date, *, everything: bool = False) -> None:
    snapshots = [from_json(file.read_text(encoding="utf-8")) for file in folder.glob("*.json")]
    postings = [job.posting for snapshot in snapshots for job in snapshot.jobs.values()]
    shown = [posting for posting in postings if everything or topic(posting) is not Topic.OTHER]
    shown.sort(key=lambda posting: (posting.company.casefold(), posting.title))

    fits: list[str] = []
    conflicts: list[str] = []
    for posting in shown:
        facts = extract(posting)
        against = flags(facts, profile, today) if profile else ()
        has_conflict = any(flag.level is Level.CONFLICT for flag in against)
        (conflicts if has_conflict else fits).append(_describe(posting, facts, against))

    print(f"{len(postings)} open, {len(postings) - len(shown)} hidden because they are not in software")
    print('"Unknown" means the posting does not say, or the rules did not understand it.')
    print(f"\n=== {len(fits)} with no conflict found ===\n")
    print("\n".join(fits))
    if conflicts:
        print(f"\n=== {len(conflicts)} with a conflict ===\n")
        print("\n".join(conflicts))


def _describe(posting: Posting, facts: Facts, against: tuple[Flag, ...]) -> str:
    known = [
        f"starts {describe_start(facts.start.value)}" if facts.start.value else "start unknown",
        describe_months(facts.term_length.value) if facts.term_length.value else "length unknown",
    ]
    lines = [f"{posting.company}: {posting.title}", f"  {'; '.join(posting.locations)} | {', '.join(known)}"]
    for flag in against:
        lines.append(f"  {flag.level.upper()}: {flag.message}")
        lines += [f'    "{_shorten(quote)}"' for quote in flag.quotes]
    for name, fact in (("start", facts.start), ("length", facts.term_length)):
        if fact.status is Status.UNCLEAR:
            lines.append(f"  UNCLEAR {name}: " + " / ".join(f'"{_shorten(quote)}"' for quote in fact.quotes))
    return "\n".join([*lines, f"  {posting.url}"])


def _shorten(quote: str) -> str:
    return shorten(quote, width=220, placeholder=" ...")


def _print_postings(postings: Iterable[Posting]) -> None:
    for posting in sorted(postings, key=lambda posting: (posting.company.casefold(), posting.title)):
        print(f"  {posting.company}: {posting.title} ({'; '.join(posting.locations)})\n    {posting.url}")


def _file(folder: Path, board: Board) -> Path:
    return folder / f"{board.source}-{quote(board.token, safe='')}.json"
