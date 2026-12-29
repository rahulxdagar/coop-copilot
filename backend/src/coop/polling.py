"""Calls many boards while each service only ever sees one request at a time."""

import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor

from coop.http import FetchError
from coop.models import Board, Source

PAUSE_SECONDS = 0.5
DEFAULT_WAIT_SECONDS = 30
LONGEST_WAIT_SECONDS = 60


def poll_politely[T](
    boards: Iterable[Board],
    visit: Callable[[Board], T],
    *,
    pause: float = PAUSE_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> list[tuple[Board, T | FetchError]]:
    """Returns an answer or an error for every board, so one broken board never stops the others."""

    def one_service(group: list[Board]) -> list[tuple[Board, T | FetchError]]:
        results: list[tuple[Board, T | FetchError]] = []
        for number, board in enumerate(group):
            if number:
                sleep(pause)
            try:
                results.append((board, _with_one_retry(board, visit, sleep)))
            except FetchError as error:
                results.append((board, error))
        return results

    boards = tuple(boards)
    groups = [[board for board in boards if board.source is source] for source in Source]
    with ThreadPoolExecutor(max_workers=len(groups)) as pool:
        return [result for group in pool.map(one_service, groups) for result in group]


def _with_one_retry[T](board: Board, visit: Callable[[Board], T], sleep: Callable[[float], None]) -> T:
    try:
        return visit(board)
    except FetchError as error:
        if error.status != 429:
            raise
        wait = DEFAULT_WAIT_SECONDS if error.retry_after is None else error.retry_after
        sleep(min(wait, LONGEST_WAIT_SECONDS))
        return visit(board)
