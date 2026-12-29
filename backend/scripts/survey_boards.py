"""Calls every candidate board once and counts its Canadian student postings.

Usage: uv run python scripts/survey_boards.py candidates.json results.json [folder for raw answers]
The candidates file is a list of {"source": ..., "token": ...}.
"""

import json
import sys
from pathlib import Path
from typing import Any

from coop import http
from coop.boards import board_url, parse_board
from coop.filters import is_in_canada, is_student_job, is_wanted
from coop.http import FetchError
from coop.models import Board, Source
from coop.polling import poll_politely


def main() -> None:
    candidates = json.loads(Path(sys.argv[1]).read_text())
    raw_folder = Path(sys.argv[3]) if len(sys.argv) > 3 else None

    def survey(board: Board) -> dict[str, Any]:
        body = http.get(board_url(board)).body or b""
        if raw_folder:
            (raw_folder / f"{board.source}__{board.token}.json").write_bytes(body)
        postings = parse_board(board, body)
        return {
            "bytes": len(body),
            "postings": len(postings),
            "canada": sum(map(is_in_canada, postings)),
            "student": sum(map(is_student_job, postings)),
            "wanted": [posting.title for posting in postings if is_wanted(posting)],
        }

    boards = [Board(Source(c["source"]), c["token"], c["token"]) for c in candidates]
    rows = [
        {"source": board.source.value, "token": board.token}
        | ({"error": str(answer)} if isinstance(answer, FetchError) else answer)
        for board, answer in poll_politely(boards, survey)
    ]
    rows.sort(key=lambda row: -len(row.get("wanted", [])))
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(rows)} boards called, {sum('error' in row for row in rows)} failed")


if __name__ == "__main__":
    main()
