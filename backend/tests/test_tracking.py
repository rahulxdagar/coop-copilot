import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from coop.boards import BoardResult
from coop.models import Posting, Source
from coop.tracking import Changes, Snapshot, compare, from_json, to_json

NOW = datetime(2026, 12, 29, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)
JOB = Posting(
    source=Source.ASHBY,
    board="example",
    id="1",
    company="Example",
    title="Développeur, Intern",
    locations=("Montréal, QC",),
    url="https://example.com/1",
    text="Build things.",
    published_at=NOW,
)
OTHER = replace(JOB, id="2")


def fetched(*postings: Posting) -> BoardResult:
    return BoardResult(postings=postings, etag='"v1"')


UNCHANGED = BoardResult(postings=None, etag='"v1"')


def run(*results: BoardResult) -> Changes:
    """Feeds the results in one hour apart and returns the last comparison."""
    snapshot = Snapshot()
    for hour, result in enumerate(results):
        changes = compare(snapshot, result, NOW + hour * HOUR)
        snapshot = changes.snapshot
    return changes


def test_first_time_seen_is_new() -> None:
    assert run(fetched(JOB)).new == (JOB,)


def test_seen_before_is_not_new_again() -> None:
    changes = run(fetched(JOB), fetched(JOB))
    assert (changes.new, changes.changed, changes.closed) == ((), (), ())
    assert changes.snapshot.jobs[JOB.key].first_seen == NOW


def test_edited_posting_is_changed_and_keeps_its_first_seen_time() -> None:
    edited = replace(JOB, text="Build better things.")
    changes = run(fetched(JOB), fetched(edited))
    assert (changes.new, changes.changed) == ((), (edited,))
    assert changes.snapshot.jobs[JOB.key].first_seen == NOW


def test_missing_once_is_not_closed() -> None:
    assert run(fetched(JOB), fetched()).closed == ()


def test_missing_twice_in_a_row_is_closed_and_forgotten() -> None:
    changes = run(fetched(JOB), fetched(), fetched())
    assert changes.closed == (JOB,)
    assert changes.snapshot.jobs == {}


def test_coming_back_resets_the_count() -> None:
    changes = run(fetched(JOB), fetched(), fetched(JOB), fetched())
    assert (changes.new, changes.closed) == ((), ())


def test_unchanged_board_confirms_that_a_missing_job_is_gone() -> None:
    changes = run(fetched(JOB, OTHER), fetched(OTHER), UNCHANGED)
    assert changes.closed == (JOB,)
    assert list(changes.snapshot.jobs) == [OTHER.key]


def test_unchanged_board_keeps_its_jobs() -> None:
    changes = run(fetched(JOB), UNCHANGED, UNCHANGED, UNCHANGED)
    assert (changes.new, changes.changed, changes.closed) == ((), (), ())
    assert list(changes.snapshot.jobs) == [JOB.key]


def test_other_jobs_on_the_board_are_ignored() -> None:
    assert run(fetched(replace(JOB, title="Staff Engineer"))).snapshot.jobs == {}


def test_snapshot_survives_saving_and_loading() -> None:
    snapshot = run(fetched(JOB, OTHER), fetched(OTHER)).snapshot
    assert from_json(to_json(snapshot)) == snapshot


def test_deadline_survives_and_older_files_without_one_still_load() -> None:
    saved = to_json(run(fetched(replace(JOB, deadline=date(2027, 1, 8)))).snapshot)
    [job] = from_json(saved).jobs.values()
    assert job.posting.deadline == date(2027, 1, 8)
    older = json.loads(saved)
    del older["jobs"][JOB.key]["posting"]["deadline"]
    [job] = from_json(json.dumps(older)).jobs.values()
    assert job.posting.deadline is None


def test_new_rules_ask_for_the_whole_board_again() -> None:
    snapshot = run(fetched(JOB)).snapshot
    assert snapshot.usable_etag == '"v1"'
    assert replace(snapshot, rules_version="older").usable_etag is None
