from pathlib import Path

import pytest

from coop import cli
from coop.boards import BoardResult, parse_board
from coop.companies import load_boards
from coop.http import FetchError
from coop.models import Board, Source

SAMPLE = Path(__file__).parent / "samples" / "greenhouse.json"
GOOD = Board(Source.GREENHOUSE, "example", "Example")
BROKEN = Board(Source.LEVER, "broken", "Broken Inc")


def test_every_company_is_listed_once() -> None:
    boards = load_boards()
    assert len(boards) == 40
    assert len({(board.source, board.token) for board in boards}) == 40


def test_poll_reports_a_job_once_and_names_the_failed_board(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_fetch(board: Board, etag: str | None) -> BoardResult:
        if board == BROKEN:
            raise FetchError("answered 500", status=500)
        if etag == '"v1"':
            return BoardResult(postings=None, etag=etag)
        return BoardResult(postings=parse_board(board, SAMPLE.read_bytes()), etag='"v1"')

    monkeypatch.setattr(cli, "load_boards", lambda: (GOOD, BROKEN))
    monkeypatch.setattr(cli, "fetch_board", fake_fetch)

    cli.poll(tmp_path)
    first = capsys.readouterr().out
    assert "1 new\n  Example: AI Software Intern (Canada) (Toronto, Ontario, Canada)" in first
    assert "failed: Broken Inc: answered 500" in first

    cli.poll(tmp_path)
    second = capsys.readouterr().out
    assert "0 new" in second
    assert "1 of 2 boards answered, 1 of them unchanged" in second

    cli.show_jobs(tmp_path)
    assert capsys.readouterr().out.startswith("1 open\n")
