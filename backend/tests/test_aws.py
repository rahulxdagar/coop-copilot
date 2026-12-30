"""Runs the three functions against moto, which imitates the AWS services in memory."""

import json
import os
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path
from typing import Any, Final

import boto3
import pytest
from moto import mock_aws
from moto.ses.models import ses_backends

from coop import aws, collect
from coop.boards import BoardResult, parse_board
from coop.digest import NotSent
from coop.http import FetchError
from coop.models import Board, Source

SAMPLE = Path(__file__).parent / "samples" / "greenhouse.json"
REGION: Final = "ca-central-1"
EMAIL = "me@example.com"
BOARD = Board(Source.GREENHOUSE, "example inc", "Example")
RUN = {"run": "2026-12-29T15:00:00Z"}


@pytest.fixture(autouse=True)
def cloud(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setattr("time.sleep", lambda _: None)
    aws._client.cache_clear()
    with mock_aws():
        bucket, table = "coop-test", "coop-test"
        boto3.client("s3").create_bucket(
            Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": REGION}
        )
        boto3.client("dynamodb").create_table(
            TableName=table,
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        queue = boto3.client("sqs").create_queue(
            QueueName="boards.fifo",
            Attributes={"FifoQueue": "true", "ContentBasedDeduplication": "true"},
        )
        monkeypatch.setenv("BUCKET", bucket)
        monkeypatch.setenv("TABLE", table)
        monkeypatch.setenv("QUEUE_URL", queue["QueueUrl"])
        monkeypatch.setenv("EMAIL", EMAIL)
        monkeypatch.setenv("TIME_ZONE", "America/Toronto")
        yield
    aws._client.cache_clear()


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


def saved(name: str) -> str:
    return boto3.client("s3").get_object(Bucket="coop-test", Key=name)["Body"].read().decode()


def test_every_board_gets_one_message_and_each_service_is_a_group() -> None:
    aws.dispatch(RUN, None)
    aws.dispatch(RUN, None)  # The schedule may fire twice.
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
    assert len(seen) == len(set(seen)) == 40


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
    queue = aws._client("sqs")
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


@pytest.mark.usefixtures("board")
def test_the_profile_in_the_bucket_is_used() -> None:
    verify_address()
    example = json.loads((Path(__file__).parents[1] / "profile.example.json").read_text())
    boto3.client("s3").put_object(Bucket="coop-test", Key="profile.json", Body=json.dumps(example))
    profile = aws.BucketStore(boto3.client("s3")).profile()
    assert profile
    assert profile.school == example["school"]
