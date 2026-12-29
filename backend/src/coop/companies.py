"""The company boards we check. How they were chosen is in docs/boards.md."""

import json
from importlib.resources import files

from coop.models import Board, Source


def load_boards() -> tuple[Board, ...]:
    rows = json.loads(files("coop").joinpath("companies.json").read_text(encoding="utf-8"))
    return tuple(Board(Source(row["source"]), row["token"], row["company"]) for row in rows)
