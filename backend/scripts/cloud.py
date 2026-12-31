"""Looks after what this app has on AWS. Sign in first, with `aws login`. See docs/deploy.md.

profile  sends .local/profile.json, so that the emails and the web app know what to look for
start    checks the boards now, without waiting for the next hour (Freehire only if the UTC hour divides by 3)
site     builds the web app and puts it online
login    makes your login for the web app: cloud.py login you@example.com
copy     saves everything to a folder on this computer
remove   does the same, asks, and then removes everything from AWS
"""

import argparse
import base64
import json
import mimetypes
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import boto3
from botocore.exceptions import ClientError, WaiterError

from coop.export import profile_as_json
from coop.people import APPLICATION, OWNER, People, unpack
from coop.profile import load_profile

REGION: Final = "ca-central-1"
APP = "CoopAlerts"
SITE = "CoopSite"
CDK = "CDKToolkit"
"""Made by `cdk bootstrap`. Its bucket holds the deployed code, and stays when the stack is removed."""
STACKS = ("CoopGitHub", SITE, APP, "CoopBudget")
"""In the order of removal. The budget goes last, so that it warns until the end."""
LOCAL = Path(__file__).parents[1] / ".local"
WEB = Path(__file__).parents[2] / "web"


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="cloud.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("profile", "start", "site", "login", "copy", "remove"))
    parser.add_argument("email", nargs="?", help="only for login")
    args = parser.parse_args()
    command = args.command
    if (command == "login") != bool(args.email):
        parser.error("login needs an email address, and nothing else does")
    now = datetime.now(UTC)
    if command == "profile":
        send_profile(LOCAL / "profile.json")
    elif command == "start":
        start(now)
    elif command == "site":
        subprocess.run(["npm", "run", "build:private"], cwd=WEB, check=True)  # noqa: S607
        send_site(WEB / "dist-private")
    elif command == "login":
        make_login(args.email)
    elif command == "copy":
        copy(_new_folder(now))
    else:
        remove(_new_folder(now), input)


def send_profile(file: Path) -> None:
    profile = load_profile(file.read_text(encoding="utf-8"))
    table = boto3.resource("dynamodb", region_name=REGION).Table(_outputs(APP)["TableName"])
    People(table).save_profile(OWNER, profile_as_json(profile))
    print("Profile sent")


def start(now: datetime) -> None:
    event = json.dumps({"run": now.isoformat()})
    name = _outputs(APP)["DispatchName"]
    answer = _client("lambda").invoke(FunctionName=name, Payload=event.encode())
    if "FunctionError" in answer:
        raise SystemExit(f"The function crashed: {answer['Payload'].read().decode()}")
    print("The boards are on the queue. The email with new jobs comes at 27 minutes past the hour.")


def send_site(folder: Path) -> None:
    """Puts the built web app online, and tells it where the login is."""
    outputs = _outputs(SITE)
    s3, bucket = _client("s3"), outputs["SiteBucketName"]
    settings = {"login": outputs["LoginAddress"], "client": outputs["ClientId"]}
    (folder / "config.json").write_text(json.dumps(settings), encoding="utf-8")
    # index.html goes last, because it names the other files.
    files = sorted(
        (file for file in folder.rglob("*") if file.is_file()), key=lambda file: file.name == "index.html"
    )
    for file in files:
        name = file.relative_to(folder).as_posix()
        # A file in assets/ has a name made from its content, so it never changes.
        lasting = name.startswith("assets/")
        s3.put_object(
            Bucket=bucket,
            Key=name,
            Body=file.read_bytes(),
            ContentType=mimetypes.guess_type(name)[0] or "application/octet-stream",
            CacheControl="public, max-age=31536000, immutable" if lasting else "no-cache",
        )
    print(f"{len(files)} files are online: {outputs['SiteAddress']}")


def make_login(email: str) -> None:
    """Cognito emails a temporary password, which works once. Nobody else sees it, not even this script."""
    outputs = _outputs(SITE)
    login = _client("cognito-idp")
    if login.list_users(UserPoolId=outputs["PoolId"], Limit=1)["Users"]:
        raise SystemExit("There is a login already. This app is for one person.")
    login.admin_create_user(
        UserPoolId=outputs["PoolId"],
        Username=OWNER,
        UserAttributes=[{"Name": "email", "Value": email}, {"Name": "email_verified", "Value": "true"}],
        DesiredDeliveryMediums=["EMAIL"],
    )
    print(f"An email with a temporary password is on its way. Then log in: {outputs['SiteAddress']}")


def copy(folder: Path) -> None:
    """Saves the files in the layout of .local/, so `coop jobs --data <folder>` can read them.

    The web app can read tracker.json, with "Load a copy".
    """
    outputs = _outputs(APP)
    files = 0
    for page in _client("s3").get_paginator("list_objects_v2").paginate(Bucket=outputs["BucketName"]):
        for entry in page.get("Contents", []):
            file = folder / entry["Key"]
            if not file.resolve().is_relative_to(folder.resolve()):
                raise SystemExit(f"Stopped at a file with a strange name: {entry['Key']}")
            file.parent.mkdir(parents=True, exist_ok=True)
            answer = _client("s3").get_object(Bucket=outputs["BucketName"], Key=entry["Key"])
            file.write_bytes(answer["Body"].read())
            files += 1

    pages = _client("dynamodb").get_paginator("scan").paginate(TableName=outputs["TableName"])
    rows = [row for page in pages for row in page["Items"]]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "table.json").write_text(json.dumps(rows, indent=1, default=_bytes), encoding="utf-8")
    applications = [unpack(row["data"]["B"]) for row in rows if row["sk"]["S"].startswith(APPLICATION)]
    tracker = {"made_at": datetime.now(UTC).isoformat(), "applications": applications}
    (folder / "tracker.json").write_text(json.dumps(tracker, ensure_ascii=False, indent=1), encoding="utf-8")
    sent = {
        row["sk"]["S"].removeprefix("SENT#"): {
            name: row[name]["S"] for name in ("claimed", "sent") if name in row
        }
        for row in rows
        if row["sk"]["S"].startswith("SENT#")
    }
    (folder / "sent.json").write_text(json.dumps(sent, indent=1), encoding="utf-8")
    print(f"{files} files and {len(rows)} table rows saved to {folder}")


def remove(folder: Path, ask: Callable[[str], str]) -> None:
    there = _stacks()
    ours = [name for name in STACKS if name in there]
    # Another app in the same account may need what the bootstrap made.
    others = sorted(there - set(STACKS) - {CDK})
    if CDK in there and not others:
        ours.append(CDK)
    if not ours:
        print("Nothing of this app is on AWS")
        return

    # A first deployment that failed leaves an empty stack.
    if APP in ours and _outputs(APP):
        copy(folder)
    account = _client("sts").get_caller_identity()["Account"]
    print(f"\nThis removes from the AWS account {account}: {', '.join(ours)}")
    if others:
        print(f"These are not from this app and stay: {', '.join(others)}")
    if ask('Type "remove" to go on: ').strip() != "remove":
        print("Nothing was removed")
        return

    for name in ours:
        outputs = _outputs(name)
        bucket = outputs.get("BucketName") or outputs.get("SiteBucketName")
        _remove_stack(name, bucket)
        if name == CDK and bucket:
            _empty(bucket)
            _client("s3").delete_bucket(Bucket=bucket)
        print(f"Removed {name}")
    if left := _stacks() & set(ours):
        raise SystemExit(f"Still there: {', '.join(sorted(left))}")
    print("Done. Look at the AWS bill once more in a few days.")


def _remove_stack(name: str, bucket: str | None) -> None:
    """The bucket has to be empty, and a check that is still running can write one more file: two tries."""
    stacks = _client("cloudformation")
    for is_last in (False, True):
        if bucket and name != CDK:
            _empty(bucket)
        stacks.delete_stack(StackName=name)
        try:
            # The web app is in many places in the world, so removing it takes a while.
            patience = {"Delay": 5, "MaxAttempts": 480}
            stacks.get_waiter("stack_delete_complete").wait(StackName=name, WaiterConfig=patience)
        except WaiterError as error:
            if is_last:
                raise SystemExit(f"AWS could not remove {name}. The CloudFormation page says why.") from error
        else:
            return


def _empty(bucket: str) -> None:
    try:
        boto3.resource("s3", region_name=REGION).Bucket(bucket).object_versions.delete()
    except ClientError as error:
        if error.response["Error"]["Code"] != "NoSuchBucket":
            raise


def _stacks() -> set[str]:
    pages = _client("cloudformation").get_paginator("describe_stacks").paginate()
    return {stack["StackName"] for page in pages for stack in page["Stacks"]}


def _outputs(stack: str) -> dict[str, str]:
    try:
        (found,) = _client("cloudformation").describe_stacks(StackName=stack)["Stacks"]
    except ClientError as error:
        if "does not exist" in str(error):
            raise SystemExit(f"{stack} is not on AWS yet. See docs/deploy.md.") from None
        raise
    return {one["OutputKey"]: one["OutputValue"] for one in found.get("Outputs", [])}


def _bytes(value: Any) -> str:
    return base64.b64encode(value).decode()


def _new_folder(now: datetime) -> Path:
    return LOCAL / f"aws-{now:%Y-%m-%d-%H%M%S}"


def _client(name: Any) -> Any:
    return boto3.client(name, region_name=REGION)


if __name__ == "__main__":
    main()
