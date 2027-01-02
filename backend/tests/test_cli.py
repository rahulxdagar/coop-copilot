import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from coop import cli, collect
from coop.boards import BoardResult, parse_board
from coop.companies import load_boards
from coop.http import FetchError
from coop.models import Board, Posting, Source
from coop.tracking import Snapshot, compare

SAMPLE = Path(__file__).parent / "samples" / "greenhouse.json"
EXAMPLE_PROFILE = Path(__file__).parents[1] / "profile.example.json"
GOOD = Board(Source.GREENHOUSE, "example", "Example")
BROKEN = Board(Source.LEVER, "broken", "Broken Inc")


def test_every_company_is_listed_once() -> None:
    boards = load_boards()
    assert len(boards) == 103
    assert len({(board.source, board.token) for board in boards}) == 103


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
    monkeypatch.setattr(collect, "fetch_board", fake_fetch)

    cli.poll(tmp_path / "boards")
    first = capsys.readouterr().out
    assert "1 new\n  Example: AI Software Intern (Canada) (Toronto, Ontario, Canada)" in first
    assert "failed: Broken Inc: answered 500" in first

    cli.poll(tmp_path / "boards")
    second = capsys.readouterr().out
    assert "0 new" in second
    assert "1 of 2 boards answered, 1 of them unchanged" in second

    cli.show_jobs(tmp_path, date(2026, 12, 29))
    shown = capsys.readouterr().out
    assert "Copy profile.example.json" in shown
    assert "1 open, 1 of them different jobs" in shown
    assert "=== 1 with no conflict found ===" in shown


def test_jobs_with_a_conflict_are_listed_last_with_the_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    board = Board(Source.LEVER, "x", "Example")
    monkeypatch.setattr(cli, "load_boards", lambda: (board,))

    def posting(title: str, text: str = "") -> Posting:
        return Posting(
            Source.LEVER, "x", title, "Example", title, ("Ottawa, ON",), "https://example.com", text
        )

    postings = (
        posting("A Software Intern", "Maximum 3 years of experience"),
        posting("B Software Intern"),
        posting("C Finance Intern"),
    )
    now = datetime(2026, 12, 29, tzinfo=UTC)
    changes = compare(Snapshot(), BoardResult(postings, None), now)
    collect.FolderStore(tmp_path / "boards").save(board, changes.snapshot)
    profile = json.loads(EXAMPLE_PROFILE.read_text())
    (tmp_path / "profile.json").write_text(json.dumps(profile))
    cli.show_jobs(tmp_path, now.date())
    assert "CONFLICT" not in capsys.readouterr().out

    (tmp_path / "profile.json").write_text(json.dumps(profile | {"years_of_experience": 4}))
    cli.show_jobs(tmp_path, now.date())
    out = capsys.readouterr().out
    assert out.startswith("3 open, 2 of them different jobs in software, data or AI")
    assert out.index("B Software Intern") < out.index("1 with a conflict") < out.index("A Software Intern")
    assert "at most 3 years of experience, you have 4" in out
    assert '"Maximum 3 years of experience"' in out

    cli.write_digest(tmp_path, now.date(), now)
    assert "1 new, email written to" in capsys.readouterr().out
    cli.write_digest(tmp_path, now.date(), now)
    assert "Nothing new, so no email" in capsys.readouterr().out
    assert len(list((tmp_path / "outbox").glob("*.html"))) == 1

    cli.write_export(tmp_path, now)
    assert "2 jobs written to" in capsys.readouterr().out
    assert len(json.loads((tmp_path / "web.json").read_text())["jobs"]) == 2
