from collections.abc import Iterator
from typing import Final

import boto3
import pytest
from moto import mock_aws

from coop import aws

REGION: Final = "ca-central-1"
EMAIL = "me@example.com"


@pytest.fixture
def services(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The bucket, the table and the queue, imitated by moto."""
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setattr("time.sleep", lambda _: None)
    aws.client.cache_clear()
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
    aws.client.cache_clear()
