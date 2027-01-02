"""The three functions that run every hour on AWS, and the parts that talk to its services.

    Scheduler, every hour        -> dispatch -> queue, one message per board -> work -> bucket
    Scheduler, 20 minutes later  -> digest   -> email, and one file with all jobs for the web app

Lambda has boto3 built in, so nothing needs to be packaged with this code.
"""

import gzip
import json
import os
import time
from collections.abc import Iterable
from dataclasses import asdict
from datetime import UTC, datetime
from functools import cache
from itertools import batched
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from coop import follow
from coop.collect import all_jobs, check_board, file_name, still_open
from coop.companies import load_boards
from coop.digest import Email, NotSent, send_new
from coop.export import export
from coop.http import FetchError
from coop.matches import match_all, read_all
from coop.models import Board, Source
from coop.people import OWNER, People, key
from coop.polling import PAUSE_SECONDS
from coop.tracking import Snapshot, from_json, to_json

if TYPE_CHECKING:
    from types_boto3_dynamodb.service_resource import Table
    from types_boto3_s3 import S3Client
    from types_boto3_sesv2 import SESV2Client

type Event = dict[str, Any]

BATCH = 10
"""The most messages that one call to the queue can take."""
EVERY_HOURS = 3
_RARELY = (Source.FREEHIRE,)
"""It is a free service for people, and one check takes 35 requests."""
RETRY_SECONDS = 30
LONGEST_RETRY_SECONDS = 15 * 60
JOBS_KEY = "jobs.json.gz"
"""Every open job with what it asks. The web app shows this file."""


def dispatch(event: Event, _context: object) -> None:
    """Puts every board on the queue.

    The group of a message is its job service. The queue hands out one message per group at a time, so each
    service only ever sees one request at a time. The time of the run is part of the message, because the
    queue drops a message that it has just seen: if the schedule fires twice, the boards are checked once.
    """
    queue = client("sqs")
    hour = datetime.fromisoformat(event["run"]).hour
    now = (board for board in load_boards() if board.source not in _RARELY or hour % EVERY_HOURS == 0)
    for boards in batched(now, BATCH, strict=False):
        answer = queue.send_message_batch(
            QueueUrl=os.environ["QUEUE_URL"],
            Entries=[
                {
                    "Id": str(number),
                    "MessageBody": json.dumps(asdict(board) | {"run": event["run"]}),
                    "MessageGroupId": board.source,
                }
                for number, board in enumerate(boards)
            ],
        )
        if failed := answer.get("Failed"):
            raise RuntimeError(f"The queue refused {len(failed)} boards: {failed[0]['Code']}")


def work(event: Event, _context: object) -> Event:
    """Checks one board.

    If the board does not answer, its message goes back to the queue. The other boards of the same service
    wait with it, which is right when a service asks us to slow down. After three tries the message moves to
    the dead-letter queue, and an alarm sends an email.
    """
    (record,) = event["Records"]
    message = json.loads(record["body"])
    board = Board(Source(message["source"]), message["token"], message["company"])
    try:
        changes, is_same = check_board(board, BucketStore(client("s3")), _now())
    except FetchError as error:
        log(board=board.company, error=str(error))
        wait = RETRY_SECONDS if error.retry_after is None else error.retry_after
        client("sqs").change_message_visibility(
            QueueUrl=os.environ["QUEUE_URL"],
            ReceiptHandle=record["receiptHandle"],
            VisibilityTimeout=min(wait, LONGEST_RETRY_SECONDS),
        )
        return {"batchItemFailures": [{"itemIdentifier": record["messageId"]}]}
    log(
        board=board.company,
        same=is_same,
        new=len(changes.new),
        changed=len(changes.changed),
        closed=len(changes.closed),
    )
    time.sleep(PAUSE_SECONDS)
    return {"batchItemFailures": []}


MORNING = 8
"""The hour, in your time zone, from which the email with all open jobs is sent, once a day."""


def digest(_event: Event, _context: object) -> None:
    """Sends the email of the morning, or one with what is new. Most hours there is nothing to send.

    If the email of the morning does not work, the next hour tries again.

    The file for the web app comes first, so that a problem with the email never makes the web app old.
    """
    now = _now()
    store = BucketStore(client("s3"))
    everything = all_jobs(load_boards(), store)
    jobs = still_open(everything)
    readings = read_all(jobs)
    store.save_jobs(export(readings, None, now))
    here = now.astimezone(ZoneInfo(os.environ["TIME_ZONE"]))
    people = People(table())
    applications = people.load(OWNER)["applications"]
    count = send_new(
        match_all(readings, people.profile(OWNER), here.date()),
        TableSentLog(table()),
        SesMailer(client("sesv2"), os.environ["EMAIL"]),
        now,
        changes=follow.changes(applications, everything, readings),
        applied=follow.applied_to(applications),
        morning=here.date() if here.hour >= MORNING else None,
    )
    log(open=len(jobs), software=len(readings), sent=count)


def _now() -> datetime:
    """Tests replace it, because the time of day decides which email goes out."""
    return datetime.now(UTC)


class BucketStore:
    def __init__(self, client: S3Client) -> None:
        self._client = client
        self._bucket = os.environ["BUCKET"]

    def load(self, board: Board) -> Snapshot:
        text = self._read(f"boards/{file_name(board)}")
        return from_json(text) if text else Snapshot()

    def save(self, board: Board, snapshot: Snapshot) -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=f"boards/{file_name(board)}",
            Body=to_json(snapshot).encode(),
            ContentType="application/json",
        )

    def save_jobs(self, content: str) -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=JOBS_KEY,
            Body=gzip.compress(content.encode()),
            ContentType="application/json",
            ContentEncoding="gzip",
        )

    def _read(self, key: str) -> str | None:
        try:
            return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read().decode()
        except self._client.exceptions.NoSuchKey:
            return None


_SENT = "SENT#"


class TableSentLog:
    """The sent log in DynamoDB. The table refuses the second claim, even at the same moment."""

    def __init__(self, table: Table) -> None:
        self._table = table

    def known(self) -> set[str]:
        question: dict[str, Any] = {
            "KeyConditionExpression": "pk = :pk AND begins_with(sk, :sk)",
            "ExpressionAttributeValues": {":pk": key(OWNER), ":sk": _SENT},
            "ProjectionExpression": "sk",
        }
        names: set[str] = set()
        while True:
            page = self._table.query(**question)
            names |= {str(row["sk"]).removeprefix(_SENT) for row in page["Items"]}
            if "LastEvaluatedKey" not in page:
                return names
            question["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def claim(self, job: str, now: datetime) -> bool:
        try:
            self._table.put_item(
                Item={**self._key(job), "claimed": now.isoformat()},
                ConditionExpression="attribute_not_exists(sk)",
            )
        except self._table.meta.client.exceptions.ConditionalCheckFailedException:
            return False
        return True

    def confirm(self, jobs: Iterable[str], now: datetime) -> None:
        for job in jobs:
            self._table.update_item(
                Key=self._key(job),
                UpdateExpression="SET sent = :now",
                ExpressionAttributeValues={":now": now.isoformat()},
            )

    def release(self, jobs: Iterable[str]) -> None:
        for job in jobs:
            self._table.delete_item(Key=self._key(job))

    def _key(self, job: str) -> dict[str, str]:
        return {"pk": key(OWNER), "sk": _SENT + job}


class SesMailer:
    """Sends from your own address to your own address, which needs no approval from AWS."""

    def __init__(self, client: SESV2Client, address: str) -> None:
        self._client = client
        self._address = address

    def send(self, email: Email) -> None:
        try:
            self._client.send_email(
                FromEmailAddress=f"Co-op Copilot <{self._address}>",
                Destination={"ToAddresses": [self._address]},
                Content={
                    "Simple": {
                        "Subject": {"Data": email.subject, "Charset": "UTF-8"},
                        "Body": {
                            "Text": {"Data": email.text, "Charset": "UTF-8"},
                            "Html": {"Data": email.html, "Charset": "UTF-8"},
                        },
                    }
                },
            )
        except ClientError as error:
            if error.response["ResponseMetadata"]["HTTPStatusCode"] >= 500:
                raise
            # The full message has the email address in it, which does not belong in a log.
            raise NotSent(f"SES refused the email: {error.response['Error']['Code']}") from None


@cache
def client(name: Any) -> Any:
    """Kept between runs, because connecting takes longer than the work."""
    # Trying again after a lost answer could send the same email twice.
    attempts = 1 if name == "sesv2" else 4
    return boto3.client(name, config=Config(retries={"total_max_attempts": attempts, "mode": "standard"}))


def table() -> Table:
    return boto3.resource("dynamodb").Table(os.environ["TABLE"])


def log(**values: object) -> None:
    print(json.dumps(values, ensure_ascii=False))
