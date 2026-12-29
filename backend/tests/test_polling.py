import time
from collections import Counter
from threading import Lock

from coop.http import FetchError
from coop.models import Board, Source
from coop.polling import poll_politely

BOARDS = [Board(source, str(number), "Example") for source in Source for number in range(4)]


def test_each_service_sees_one_request_at_a_time() -> None:
    lock = Lock()
    running: Counter[Source] = Counter()
    most_at_once: Counter[Source] = Counter()

    def visit(board: Board) -> str:
        with lock:
            running[board.source] += 1
            most_at_once[board.source] = max(most_at_once[board.source], running[board.source])
        time.sleep(0.005)
        with lock:
            running[board.source] -= 1
        return board.token

    results = poll_politely(BOARDS, visit, pause=0)
    assert most_at_once == dict.fromkeys(Source, 1)
    assert [board for board, _ in results] == BOARDS


def test_one_broken_board_does_not_stop_the_others() -> None:
    def visit(board: Board) -> str:
        if board == BOARDS[1]:
            raise FetchError("broken", status=500)
        return "ok"

    answers = [answer for _, answer in poll_politely(BOARDS, visit, pause=0)]
    assert isinstance(answers[1], FetchError)
    assert answers.count("ok") == len(BOARDS) - 1


def test_waits_as_long_as_a_busy_service_asks_then_tries_once_more() -> None:
    calls = 0
    waits: list[float] = []

    def visit(board: Board) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise FetchError("busy", status=429, retry_after=7)
        return "ok"

    assert poll_politely(BOARDS[:1], visit, sleep=waits.append) == [(BOARDS[0], "ok")]
    assert waits == [7]


def test_gives_up_on_a_service_that_stays_busy_and_never_waits_over_a_minute() -> None:
    waits: list[float] = []

    def visit(board: Board) -> str:
        raise FetchError("busy", status=429, retry_after=3600)

    [(_, answer)] = poll_politely(BOARDS[:1], visit, sleep=waits.append)
    assert isinstance(answer, FetchError)
    assert waits == [60]
