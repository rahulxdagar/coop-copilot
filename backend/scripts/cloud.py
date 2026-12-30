"""Looks after what this app has on AWS. Sign in first, with `aws login`. See docs/deploy.md.

profile  sends .local/profile.json, so that the emails know what to look for
start    checks every board now, without waiting for the next hour
copy     saves everything to a folder on this computer
remove   does the same, asks, and then removes everything from AWS
"""

import argparse
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import boto3
from botocore.exceptions import ClientError, WaiterError

from coop.profile import load_profile

REGION: Final = "ca-central-1"
APP = "CoopAlerts"
CDK = "CDKToolkit"
"""Made by `cdk bootstrap`. Its bucket holds the deployed code, and stays when the stack is removed."""
STACKS = ("CoopGitHub", APP, "CoopBudget")
"""In the order of removal. The budget goes last, so that it warns until the end."""
LOCAL = Path(__file__).parents[1] / ".local"


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="cloud.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("profile", "start", "copy", "remove"))
    command = parser.parse_args().command
    now = datetime.now(UTC)
    if command == "profile":
        send_profile(LOCAL / "profile.json")
    elif command == "start":
        start(now)
    elif command == "copy":
        copy(_new_folder(now))
    else:
        remove(_new_folder(now), input)


def send_profile(file: Path) -> None:
    text = file.read_text(encoding="utf-8")
    load_profile(text)  # A mistake should show up here, not in the next email.
    bucket = _outputs(APP)["BucketName"]
    _client("s3").put_object(Bucket=bucket, Key="profile.json", Body=text.encode())
    print("Profile sent")


def start(now: datetime) -> None:
    event = json.dumps({"run": now.isoformat()})
    name = _outputs(APP)["DispatchName"]
    answer = _client("lambda").invoke(FunctionName=name, Payload=event.encode())
    if "FunctionError" in answer:
        raise SystemExit(f"The function crashed: {answer['Payload'].read().decode()}")
    print("Every board is on the queue. The email with new jobs comes at 27 minutes past the hour.")


def copy(folder: Path) -> None:
    """Saves the files in the layout of .local/, so `coop jobs --data <folder>` can read them."""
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
    (folder / "table.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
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
        bucket = _outputs(name).get("BucketName")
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
        if bucket and name == APP:
            _empty(bucket)
        stacks.delete_stack(StackName=name)
        try:
            stacks.get_waiter("stack_delete_complete").wait(StackName=name, WaiterConfig={"Delay": 5})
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


def _new_folder(now: datetime) -> Path:
    return LOCAL / f"aws-{now:%Y-%m-%d-%H%M%S}"


def _client(name: Any) -> Any:
    return boto3.client(name, region_name=REGION)


if __name__ == "__main__":
    main()
