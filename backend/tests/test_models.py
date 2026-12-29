from dataclasses import replace
from datetime import UTC, datetime

from coop.models import Posting, Source

POSTING = Posting(
    source=Source.LEVER,
    board="example",
    id="123",
    company="Example",
    title="Software Engineering Intern",
    locations=("Ottawa, ON", "Toronto, ON"),
    url="https://jobs.lever.co/example/123",
    text="Build things.",
)


def test_key_names_the_source_board_and_id() -> None:
    assert POSTING.key == "JOB#lever#example#123"


def test_hash_changes_when_the_text_changes() -> None:
    assert replace(POSTING, text="Build other things.").content_hash != POSTING.content_hash


def test_hash_ignores_location_order_and_publish_date() -> None:
    same = replace(
        POSTING, locations=("Toronto, ON", "Ottawa, ON"), published_at=datetime(2026, 12, 29, tzinfo=UTC)
    )
    assert same.content_hash == POSTING.content_hash
