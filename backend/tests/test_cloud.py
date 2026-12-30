"""Runs the script against moto. The template has the parts of the real stack that the script touches."""

import json
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import boto3
import cloud
import pytest
from botocore.exceptions import WaiterError
from moto import mock_aws

from coop.collect import FolderStore, open_jobs
from coop.companies import load_boards
from coop.digest import FileSentLog
from coop.models import Posting
from coop.tracking import Snapshot, Tracked, to_json

NOW = datetime(2026, 12, 29, 15, tzinfo=UTC)
BOARD = load_boards()[0]
KEY = {"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}
APP = {
    "Resources": {
        "Bucket": {"Type": "AWS::S3::Bucket"},
        "Table": {
            "Type": "AWS::DynamoDB::Table",
            "Properties": {
                "KeySchema": KEY,
                "AttributeDefinitions": [
                    {"AttributeName": name, "AttributeType": "S"} for name in ("pk", "sk")
                ],
                "BillingMode": "PAY_PER_REQUEST",
            },
        },
    },
    "Outputs": {
        "BucketName": {"Value": {"Ref": "Bucket"}},
        "TableName": {"Value": {"Ref": "Table"}},
        "DispatchName": {"Value": "dispatch"},
    },
}
TOPIC = {"Resources": {"Topic": {"Type": "AWS::SNS::Topic"}}}
BOOTSTRAP = {
    "Resources": {
        "Code": {
            "Type": "AWS::S3::Bucket",
            "DeletionPolicy": "Retain",
            "Properties": {"VersioningConfiguration": {"Status": "Enabled"}},
        }
    },
    "Outputs": {"BucketName": {"Value": {"Ref": "Code"}}},
}


@pytest.fixture(autouse=True)
def account(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "testing")
    with mock_aws():
        yield


@pytest.fixture
def app() -> str:
    """The app with one job and one sent email. Returns the name of its bucket."""
    for name, template in (
        ("CoopBudget", TOPIC),
        (cloud.APP, APP),
        ("CoopGitHub", TOPIC),
        (cloud.CDK, BOOTSTRAP),
    ):
        make_stack(name, template)
    outputs = cloud._outputs(cloud.APP)
    posting = Posting(BOARD.source, BOARD.token, "1", BOARD.company, "Intern", (), "", "")
    snapshot = Snapshot(jobs={"1": Tracked(posting, NOW)})
    s3 = boto3.client("s3", region_name=cloud.REGION)
    s3.put_object(
        Bucket=outputs["BucketName"],
        Key=f"boards/{BOARD.source}-{BOARD.token}.json",
        Body=to_json(snapshot).encode(),
    )
    boto3.resource("dynamodb", region_name=cloud.REGION).Table(outputs["TableName"]).put_item(
        Item={"pk": "USER#owner", "sk": "SENT#a job", "claimed": "then", "sent": "later"}
    )
    code = cloud._outputs(cloud.CDK)["BucketName"]
    for body in (b"old", b"new"):
        s3.put_object(Bucket=code, Key="code.zip", Body=body)
    return outputs["BucketName"]


def make_stack(name: str, template: dict[str, Any]) -> None:
    stacks = boto3.client("cloudformation", region_name=cloud.REGION)
    stacks.create_stack(StackName=name, TemplateBody=json.dumps(template))


def buckets() -> list[str]:
    return [one["Name"] for one in boto3.client("s3", region_name=cloud.REGION).list_buckets()["Buckets"]]


def never(_question: str) -> str:
    raise AssertionError("There was nothing to ask")


def test_a_copy_can_be_read_like_the_files_of_this_computer(app: str, tmp_path: Path) -> None:
    cloud.copy(tmp_path / "copy")

    (job,) = open_jobs([BOARD], FolderStore(tmp_path / "copy" / "boards"))
    assert job.posting.title == "Intern"
    log = FileSentLog(tmp_path / "copy" / "sent.json")
    assert not log.claim("a job", NOW)
    assert log.claim("another job", NOW)
    assert json.loads((tmp_path / "copy" / "table.json").read_text())[0]["pk"] == {"S": "USER#owner"}


def test_a_copy_never_writes_outside_its_folder(app: str, tmp_path: Path) -> None:
    boto3.client("s3", region_name=cloud.REGION).put_object(Bucket=app, Key="../outside.json", Body=b"")
    with pytest.raises(SystemExit, match="strange name"):
        cloud.copy(tmp_path / "copy")
    assert not (tmp_path / "outside.json").exists()


def test_remove_saves_a_copy_and_leaves_nothing(app: str, tmp_path: Path) -> None:
    cloud.remove(tmp_path, lambda _: "remove")

    assert cloud._stacks() == set()
    assert buckets() == []
    assert (tmp_path / "sent.json").exists()
    assert list((tmp_path / "boards").iterdir())


@pytest.mark.parametrize("answer", ["", "yes", "Remove everything"])
def test_remove_needs_the_exact_word(app: str, tmp_path: Path, answer: str) -> None:
    cloud.remove(tmp_path, lambda _: answer)
    assert len(cloud._stacks()) == 4
    assert len(buckets()) == 2


def test_remove_does_not_touch_other_apps(
    app: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    make_stack("Shop", TOPIC)
    cloud.remove(tmp_path, lambda _: "remove")
    assert cloud._stacks() == {"Shop", cloud.CDK}
    assert "stay: Shop" in capsys.readouterr().out


def test_remove_has_nothing_to_do_in_an_empty_account(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cloud.remove(tmp_path, never)
    assert "Nothing of this app" in capsys.readouterr().out


def test_remove_stops_when_the_copy_fails(app: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_folder: Path) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(cloud, "copy", fail)
    with pytest.raises(OSError, match="disk full"):
        cloud.remove(tmp_path, never)
    assert len(cloud._stacks()) == 4


def test_the_profile_is_checked_before_it_is_sent(app: str, tmp_path: Path) -> None:
    file = tmp_path / "profile.json"
    file.write_text('{"degree": "wizard"}')
    with pytest.raises((ValueError, KeyError, TypeError)):
        cloud.send_profile(file)

    good = (Path(__file__).parents[1] / "profile.example.json").read_text()
    file.write_text(good)
    cloud.send_profile(file)
    answer = boto3.client("s3", region_name=cloud.REGION).get_object(Bucket=app, Key="profile.json")
    assert answer["Body"].read().decode() == good


def test_says_what_to_do_when_nothing_is_deployed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["cloud.py", "start"])
    with pytest.raises(SystemExit, match=r"CoopAlerts is not on AWS yet"):
        cloud.main()


@pytest.mark.parametrize(("refusals", "is_removed"), [(0, True), (1, True), (2, False)])
def test_remove_tries_again_when_a_check_was_still_writing(
    monkeypatch: pytest.MonkeyPatch, refusals: int, is_removed: bool
) -> None:
    """AWS refuses to remove a bucket that is not empty. moto does not, so this uses a stand-in."""
    steps: list[str] = []

    class Stacks:
        def delete_stack(self, StackName: str) -> None:
            steps.append(f"delete {StackName}")

        def get_waiter(self, _name: str) -> Stacks:
            return self

        def wait(self, **_: Any) -> None:
            if steps.count(f"delete {cloud.APP}") <= refusals:
                raise WaiterError("stack_delete_complete", "DELETE_FAILED", {})

    monkeypatch.setattr(cloud, "_client", lambda _: Stacks())
    monkeypatch.setattr(cloud, "_empty", lambda bucket: steps.append(f"empty {bucket}"))
    if is_removed:
        cloud._remove_stack(cloud.APP, "files")
    else:
        with pytest.raises(SystemExit, match="could not remove CoopAlerts"):
            cloud._remove_stack(cloud.APP, "files")
    assert steps == ["empty files", "delete CoopAlerts"] * min(refusals + 1, 2)


def test_remove_clears_away_a_first_deployment_that_failed(tmp_path: Path) -> None:
    make_stack(cloud.APP, TOPIC)
    cloud.remove(tmp_path / "copy", lambda _: "remove")
    assert cloud._stacks() == set()
    assert not (tmp_path / "copy").exists()


def test_start_sends_the_time_of_the_run(app: str, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    class Functions:
        def invoke(self, **call: Any) -> dict[str, Any]:
            calls.append(call)
            return {"StatusCode": 200}

    real = cloud._client
    monkeypatch.setattr(cloud, "_client", lambda name: Functions() if name == "lambda" else real(name))
    cloud.start(NOW)
    assert calls == [{"FunctionName": "dispatch", "Payload": b'{"run": "2026-12-29T15:00:00+00:00"}'}]
