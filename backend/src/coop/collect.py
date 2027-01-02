"""Checks one board and remembers the answer, in a folder on this computer or in a bucket on AWS."""

from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

from coop.boards import fetch_board
from coop.models import Board
from coop.tracking import Changes, Snapshot, Tracked, compare, from_json, to_json


class Store(Protocol):
    def load(self, board: Board) -> Snapshot:
        """An empty snapshot for a board that was never checked."""

    def save(self, board: Board, snapshot: Snapshot) -> None: ...


def check_board(board: Board, store: Store, now: datetime) -> tuple[Changes, bool]:
    """Returns what changed, and whether the board answered "nothing changed"."""
    previous = store.load(board)
    result = fetch_board(board, previous.usable_etag)
    changes = compare(previous, result, now)
    # Most checks find nothing new, and every write to a bucket costs a little.
    if changes.snapshot != previous:
        store.save(board, changes.snapshot)
    return changes, result.postings is None


def all_jobs(boards: Iterable[Board], store: Store) -> list[Tracked]:
    """Also the jobs that were missing last time, but are not confirmed as closed yet."""
    return [job for board in boards for job in store.load(board).jobs.values()]


def still_open(jobs: Iterable[Tracked]) -> list[Tracked]:
    """A job that was missing last time is probably closed."""
    return [job for job in jobs if job.misses == 0]


def open_jobs(boards: Iterable[Board], store: Store) -> list[Tracked]:
    return still_open(all_jobs(boards, store))


def file_name(board: Board) -> str:
    return f"{board.source}-{quote(board.token, safe='')}.json"


class FolderStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def load(self, board: Board) -> Snapshot:
        file = self._folder / file_name(board)
        return from_json(file.read_text(encoding="utf-8")) if file.exists() else Snapshot()

    def save(self, board: Board, snapshot: Snapshot) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        file = self._folder / file_name(board)
        # Written under another name first, so stopping halfway never leaves half a file.
        draft = file.with_suffix(".tmp")
        draft.write_text(to_json(snapshot), encoding="utf-8")
        draft.replace(file)
