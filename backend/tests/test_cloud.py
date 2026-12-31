"""Runs the script against moto. The templates have the parts of the real stacks that the script touches."""

import base64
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
from coop.people import OWNER, People, unpack
from coop.profile import load_profile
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


def site() -> dict[str, Any]:
    """moto cannot make the user pool as a part of a stack."""
    login = boto3.client("cognito-idp", region_name=cloud.REGION)
    pool = login.create_user_pool(PoolName="coop", AliasAttributes=["email"])["UserPool"]["Id"]
    return {
        "Resources": {"Files": {"Type": "AWS::S3::Bucket"}},
        "Outputs": {
            "SiteBucketName": {"Value": {"Ref": "Files"}},
            "PoolId": {"Value": pool},
            "LoginAddress": {"Value": "https://login.example.com"},
            "ClientId": {"Value": "a-client"},
            "SiteAddress": {"Value": "https://app.example.com"},
        },
    }


@pytest.fixture
def app() -> str:
    """The app with one job and one sent email. Returns the name of its bucket."""
    for name, template in (
        ("CoopBudget", TOPIC),
        (cloud.APP, APP),
        (cloud.SITE, site()),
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
    s3.put_object(Bucket=cloud._outputs(cloud.SITE)["SiteBucketName"], Key="index.html", Body=b"old")
    code = cloud._outputs(cloud.CDK)["BucketName"]
    for body in (b"old", b"new"):
        s3.put_object(Bucket=code, Key="code.zip", Body=body)
    return outputs["BucketName"]


def make_stack(name: str, template: dict[str, Any]) -> None:
    stacks = boto3.client("cloudformation", region_name=cloud.REGION)
    stacks.create_stack(StackName=name, TemplateBody=json.dumps(template))


def buckets() -> list[str]:
    return [one["Name"] for one in boto3.client("s3", region_name=cloud.REGION).list_buckets()["Buckets"]]


def people() -> People:
    name = cloud._outputs(cloud.APP)["TableName"]
    return People(boto3.resource("dynamodb", region_name=cloud.REGION).Table(name))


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


def test_a_copy_has_the_tracker_in_the_form_that_the_web_app_reads(app: str, tmp_path: Path) -> None:
    mine = {"id": "own#1", "company": "Café Réseau", "notes": "Ask about housing"}
    people().save_application(OWNER, "own#1", mine)
    cloud.copy(tmp_path)
    copy = json.loads((tmp_path / "tracker.json").read_text(encoding="utf-8"))
    assert copy["applications"] == [mine]
    # The rows are complete too, so that they could go back into a table.
    rows = json.loads((tmp_path / "table.json").read_text())
    assert unpack(base64.b64decode(rows[0]["data"]["B"])) == mine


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
    assert len(cloud._stacks()) == 5
    assert len(buckets()) == 3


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
    assert len(cloud._stacks()) == 5


def test_the_profile_is_checked_before_it_is_sent(app: str, tmp_path: Path) -> None:
    file = tmp_path / "profile.json"
    file.write_text('{"degree": "wizard"}')
    with pytest.raises((ValueError, KeyError, TypeError)):
        cloud.send_profile(file)

    assert people().profile(OWNER) is None

    example = Path(__file__).parents[1] / "profile.example.json"
    cloud.send_profile(example)
    assert people().profile(OWNER) == load_profile(example.read_text())


def test_the_web_app_goes_online_with_its_settings(app: str, tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    for name in ("index.html", "icon.svg", "assets/index-1a2b.js", "assets/archivo-3c4d.woff2"):
        (tmp_path / name).write_text(name)
    cloud.send_site(tmp_path)

    bucket = cloud._outputs(cloud.SITE)["SiteBucketName"]
    s3 = boto3.client("s3", region_name=cloud.REGION)
    seen = {}
    for one in s3.list_objects_v2(Bucket=bucket)["Contents"]:
        answer = s3.get_object(Bucket=bucket, Key=one["Key"])
        seen[one["Key"]] = (answer["ContentType"], answer["CacheControl"])
    for_ever = "public, max-age=31536000, immutable"
    assert seen == {
        "index.html": ("text/html", "no-cache"),
        "config.json": ("application/json", "no-cache"),
        "icon.svg": ("image/svg+xml", "no-cache"),
        "assets/index-1a2b.js": ("text/javascript", for_ever),
        "assets/archivo-3c4d.woff2": ("font/woff2", for_ever),
    }
    settings = json.loads(s3.get_object(Bucket=bucket, Key="config.json")["Body"].read())
    assert settings == {"login": "https://login.example.com", "client": "a-client"}
    assert s3.get_object(Bucket=bucket, Key="index.html")["Body"].read() == b"index.html"


def test_makes_one_login_and_no_second_one(app: str, capsys: pytest.CaptureFixture[str]) -> None:
    cloud.make_login("me@example.com")
    pool = cloud._outputs(cloud.SITE)["PoolId"]
    (user,) = boto3.client("cognito-idp", region_name=cloud.REGION).list_users(UserPoolId=pool)["Users"]
    assert user["Username"] == OWNER
    assert user["UserStatus"] == "FORCE_CHANGE_PASSWORD"
    assert {"Name": "email", "Value": "me@example.com"} in user["Attributes"]
    assert "me@example.com" not in capsys.readouterr().out
    with pytest.raises(SystemExit, match="a login already"):
        cloud.make_login("somebody@example.com")


@pytest.mark.parametrize("words", [["login"], ["copy", "me@example.com"]])
def test_only_login_takes_an_email_address(words: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["cloud.py", *words])
    with pytest.raises(SystemExit) as error:
        cloud.main()
    assert error.value.code == 2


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
