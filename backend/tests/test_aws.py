"""Runs the three functions against moto, which imitates the AWS services in memory."""

import gzip
import json
import os
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import boto3
import pytest
from moto.ses.models import ses_backends

from coop import aws, collect
from coop.boards import BoardResult, parse_board
from coop.digest import NotSent
from coop.http import FetchError
from coop.models import Board, Source
from coop.people import OWNER, People

SAMPLE = Path(__file__).parent / "samples" / "greenhouse.json"
REGION: Final = "ca-central-1"
EMAIL = "me@example.com"
BOARD = Board(Source.GREENHOUSE, "example inc", "Example")
RUN = {"run": "2026-12-29T15:00:00Z"}

NIGHT = datetime(2026, 12, 29, 8, tzinfo=UTC)  # 3:00 in Toronto
MORNING = datetime(2026, 12, 29, 13, 27, tzinfo=UTC)  # 8:27 in Toronto

pytestmark = pytest.mark.usefixtures("services", "night")


@pytest.fixture
def night(monkeypatch: pytest.MonkeyPatch) -> None:
    """Before the hour of the morning email, whatever the time is now."""
    monkeypatch.setattr(aws, "_now", lambda: NIGHT)


@pytest.fixture
def board(monkeypatch: pytest.MonkeyPatch) -> None:
    """One company, whose board never changes."""

    def fetch(board: Board, etag: str | None) -> BoardResult:
        if etag:
            return BoardResult(postings=None, etag=etag)
        return BoardResult(postings=parse_board(board, SAMPLE.read_bytes()), etag='"v1"')

    monkeypatch.setattr(collect, "fetch_board", fetch)
    monkeypatch.setattr(aws, "load_boards", lambda: (BOARD,))


def verify_address() -> None:
    """In moto an address counts as verified as soon as it exists."""
    boto3.client("sesv2").create_email_identity(EmailIdentity=EMAIL)


def sent() -> list[Any]:
    return ses_backends["123456789012"][REGION].sent_messages


def receive() -> dict[str, Any]:
    """Takes the next message from the queue, in the shape that Lambda gives it to a function."""
    answer = boto3.client("sqs").receive_message(QueueUrl=os.environ["QUEUE_URL"], VisibilityTimeout=60)
    return {
        "Records": [
            {"messageId": one["MessageId"], "receiptHandle": one["ReceiptHandle"], "body": one["Body"]}
            for one in answer["Messages"]
        ]
    }


def bucket_file(name: str) -> bytes:
    return boto3.client("s3").get_object(Bucket="coop-test", Key=name)["Body"].read()


def saved(name: str) -> str:
    return bucket_file(name).decode()


def test_every_board_gets_one_message_and_each_service_is_a_group() -> None:
    seen = queued(RUN)
    assert len(seen) == len(set(seen)) == 103


def test_freehire_is_only_asked_every_third_hour() -> None:
    sources = [source for source, _ in queued({"run": "2026-12-29T16:00:00Z"})]
    assert len(sources) == 99
    assert Source.FREEHIRE not in sources


def queued(run: dict[str, str]) -> list[tuple[str, str]]:
    aws.dispatch(run, None)
    aws.dispatch(run, None)  # The schedule may fire twice.
    client, url = boto3.client("sqs"), os.environ["QUEUE_URL"]
    seen: list[tuple[str, str]] = []
    while messages := client.receive_message(
        QueueUrl=url, MaxNumberOfMessages=10, AttributeNames=["MessageGroupId"]
    ).get("Messages"):
        for message in messages:
            body = json.loads(message["Body"])
            assert message["Attributes"]["MessageGroupId"] == body["source"]
            seen.append((body["source"], body["token"]))
            client.delete_message(QueueUrl=url, ReceiptHandle=message["ReceiptHandle"])
    return seen


@pytest.mark.usefixtures("board")
def test_a_new_job_goes_from_the_board_to_one_email(capsys: pytest.CaptureFixture[str]) -> None:
    verify_address()
    aws.dispatch(RUN, None)
    assert aws.work(receive(), None) == {"batchItemFailures": []}
    assert json.loads(capsys.readouterr().out) == {
        "board": "Example",
        "same": False,
        "new": 1,
        "changed": 0,
        "closed": 0,
    }
    aws.digest({}, None)
    aws.digest({}, None)
    (email,) = sent()
    assert email.subject == "1 new co-op job"
    assert email.destinations["ToAddresses"] == [EMAIL]
    log = capsys.readouterr().out
    assert [json.loads(line)["sent"] for line in log.splitlines()] == [1, 0]
    assert EMAIL not in log


@pytest.mark.usefixtures("board")
def test_the_morning_email_comes_once_a_day_even_with_nothing_new(monkeypatch: pytest.MonkeyPatch) -> None:
    verify_address()
    aws.dispatch(RUN, None)
    aws.work(receive(), None)
    aws.digest({}, None)
    for now in (MORNING, MORNING + timedelta(hours=1), MORNING + timedelta(hours=10)):
        monkeypatch.setattr(aws, "_now", lambda now=now: now)
        aws.digest({}, None)
    late = MORNING + timedelta(hours=14)  # 22:27 in Toronto, but already the next day in UTC.
    monkeypatch.setattr(aws, "_now", lambda: late)
    aws.digest({}, None)
    monkeypatch.setattr(aws, "_now", lambda: MORNING + timedelta(days=1))
    aws.digest({}, None)
    assert [email.subject for email in sent()] == [
        "1 new co-op job",
        "1 open co-op job, 1 new (December 29)",
        "1 open co-op job, 0 new (December 30)",
    ]


@pytest.mark.usefixtures("board")
def test_a_morning_email_that_was_refused_is_tried_again_in_the_next_hour(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(aws, "_now", lambda: MORNING)
    with pytest.raises(NotSent):
        aws.digest({}, None)  # The address is not verified yet.
    verify_address()
    monkeypatch.setattr(aws, "_now", lambda: MORNING + timedelta(hours=1))
    aws.digest({}, None)
    aws.digest({}, None)
    assert len(sent()) == 1


@pytest.mark.usefixtures("board")
def test_the_tracker_leaves_out_applied_jobs_and_reports_closed_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    verify_address()
    aws.dispatch(RUN, None)
    aws.work(receive(), None)
    aws.digest({}, None)
    (job,) = json.loads(gzip.decompress(bucket_file(aws.JOBS_KEY)))["jobs"]
    gone = job | {"id": "JOB#greenhouse#example inc#999", "title": "Robotics Intern", "url": ""}
    for posting in (job, gone):
        entry = {
            "id": posting["id"],
            "stage": "applied",
            "company": posting["company"],
            "title": posting["title"],
            "url": posting["url"],
            "posting": posting,
        }
        People(aws.table()).save_application(OWNER, posting["id"], entry)
    aws.digest({}, None)
    aws.digest({}, None)
    monkeypatch.setattr(aws, "_now", lambda: MORNING)
    aws.digest({}, None)
    first, closed, morning = (email.subject for email in sent())
    assert first == "1 new co-op job"
    assert closed == "Something changed for a co-op job that you follow"
    assert morning == "0 open co-op jobs, 0 new (December 29)"


def test_the_sent_list_is_read_at_once_and_has_nothing_else() -> None:
    log, now = aws.TableSentLog(aws.table()), datetime(2026, 12, 29, tzinfo=UTC)
    names = {f"JOB#lever#x#{number}" for number in range(3)}
    assert log.known() == set()
    assert all([log.claim(name, now) for name in names])
    People(aws.table()).save_application(OWNER, "JOB#lever#x#1", {"id": "JOB#lever#x#1"})
    assert log.known() == names


@pytest.mark.usefixtures("board")
def test_a_board_that_did_not_change_is_not_written_again(monkeypatch: pytest.MonkeyPatch) -> None:
    event = {"Records": [{"messageId": "1", "receiptHandle": "-", "body": json.dumps(asdict(BOARD))}]}
    aws.work(event, None)
    assert "AI Software Intern" in saved("boards/greenhouse-example%20inc.json")

    def refuse(*_: object) -> None:
        raise AssertionError("written again")

    monkeypatch.setattr(aws.BucketStore, "save", refuse)
    aws.work(event, None)


@pytest.mark.parametrize(("asked", "waits"), [(None, 30), (120, 120), (86_400, 900)])
def test_a_board_that_fails_goes_back_to_the_queue(
    monkeypatch: pytest.MonkeyPatch, asked: int | None, waits: int
) -> None:
    def fetch(board: Board, etag: str | None) -> BoardResult:
        raise FetchError("answered 429", status=429, retry_after=asked)

    monkeypatch.setattr(collect, "fetch_board", fetch)
    monkeypatch.setattr(aws, "load_boards", lambda: (BOARD,))
    aws.dispatch(RUN, None)
    event = receive()

    delays: list[int] = []
    queue = aws.client("sqs")
    monkeypatch.setattr(
        queue, "change_message_visibility", lambda **call: delays.append(call["VisibilityTimeout"])
    )
    answer = aws.work(event, None)
    assert answer == {"batchItemFailures": [{"itemIdentifier": event["Records"][0]["messageId"]}]}
    assert delays == [waits]


@pytest.mark.usefixtures("board")
def test_an_email_that_was_refused_is_sent_later_and_the_log_stays_private(
    capsys: pytest.CaptureFixture[str],
) -> None:
    aws.dispatch(RUN, None)
    aws.work(receive(), None)
    with pytest.raises(NotSent) as error:
        aws.digest({}, None)  # The address is not verified yet.
    assert EMAIL not in str(error.getrepr(chain=True))
    assert EMAIL not in capsys.readouterr().out

    verify_address()
    aws.digest({}, None)
    assert len(sent()) == 1


def test_the_email_uses_the_profile_and_the_web_app_gets_every_job(monkeypatch: pytest.MonkeyPatch) -> None:
    words = "Candidates must be Canadian citizens or permanent residents."
    postings = tuple(replace(one, text=words) for one in parse_board(BOARD, SAMPLE.read_bytes()))
    monkeypatch.setattr(collect, "fetch_board", lambda *_: BoardResult(postings=postings, etag=None))
    monkeypatch.setattr(aws, "load_boards", lambda: (BOARD,))
    verify_address()
    profile = {
        "degree": "master",
        "graduation": {"year": 2028, "month": 4},
        "school": "Example University",
        "years_of_experience": 2,
        "wanted_months": {"minimum": 4, "maximum": 8},
        "citizen_or_permanent_resident": False,
    }
    People(aws.table()).save_profile(OWNER, profile)
    aws.dispatch(RUN, None)
    aws.work(receive(), None)
    aws.digest({}, None)
    assert sent() == []
    People(aws.table()).save_profile(OWNER, profile | {"citizen_or_permanent_resident": True})
    aws.digest({}, None)
    assert len(sent()) == 1

    file = json.loads(gzip.decompress(bucket_file(aws.JOBS_KEY)))
    (job,) = file["jobs"]
    assert job["facts"]["work_authorization"]["quotes"] == [words]
    assert file["profile"] is None
    assert not file["sample"]


@pytest.mark.usefixtures("board")
def test_a_problem_with_the_email_does_not_make_the_web_app_old() -> None:
    aws.dispatch(RUN, None)
    aws.work(receive(), None)
    with pytest.raises(NotSent):
        aws.digest({}, None)  # The address is not verified yet.
    assert json.loads(gzip.decompress(bucket_file(aws.JOBS_KEY)))["jobs"]
