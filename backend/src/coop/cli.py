"""Runs the collector on this computer, with files in .local/ instead of AWS."""

import argparse
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from coop.boards import fetch_board
from coop.companies import load_boards
from coop.http import FetchError
from coop.models import Board, Posting
from coop.polling import poll_politely
from coop.tracking import Changes, Snapshot, compare, from_json, to_json


def main() -> None:
    parser = argparse.ArgumentParser(prog="coop", description=__doc__)
    parser.add_argument("command", choices=["poll", "jobs"], help="check every board, or list open jobs")
    parser.add_argument("--data", type=Path, default=Path(".local/boards"), help="folder for the snapshots")
    args = parser.parse_args()
    if args.command == "poll":
        poll(args.data)
    else:
        show_jobs(args.data)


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


def show_jobs(folder: Path) -> None:
    snapshots = [from_json(file.read_text(encoding="utf-8")) for file in folder.glob("*.json")]
    postings = [job.posting for snapshot in snapshots for job in snapshot.jobs.values()]
    print(f"{len(postings)} open")
    _print_postings(postings)


def _print_postings(postings: Iterable[Posting]) -> None:
    for posting in sorted(postings, key=lambda posting: (posting.company.casefold(), posting.title)):
        print(f"  {posting.company}: {posting.title} ({'; '.join(posting.locations)})\n    {posting.url}")


def _file(folder: Path, board: Board) -> Path:
    return folder / f"{board.source}-{quote(board.token, safe='')}.json"
