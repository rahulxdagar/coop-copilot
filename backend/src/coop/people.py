"""What belongs to a person, in the DynamoDB table. Everything of one person has the same first key.

USER#<name>  PROFILE    the answers about you
USER#<name>  APP#<id>   a job you follow, with your notes and a copy of the posting
USER#<name>  SENT#<id>  a job that was in an email, see aws.py
"""

import gzip
import json
from typing import TYPE_CHECKING, Any

from coop.profile import Profile, profile_from_json

if TYPE_CHECKING:
    from types_boto3_dynamodb.service_resource import Table

OWNER = "owner"
"""The user name that gets the emails."""
PROFILE = "PROFILE"
APPLICATION = "APP#"
MAX_ID = 500
"""Bytes. DynamoDB allows 1024 for the second key."""


class People:
    def __init__(self, table: Table) -> None:
        self._table = table

    def load(self, user: str) -> dict[str, Any]:
        applications: list[dict[str, Any]] = []
        question: dict[str, Any] = {
            "KeyConditionExpression": "pk = :pk AND begins_with(sk, :sk)",
            "ExpressionAttributeValues": {":pk": key(user), ":sk": APPLICATION},
            # Otherwise a change from a moment ago could be missing, and the web app would show the old notes.
            "ConsistentRead": True,
        }
        while True:
            page = self._table.query(**question)
            applications += [unpack(row["data"]) for row in page["Items"]]
            if "LastEvaluatedKey" not in page:
                return {"profile": self._profile(user), "applications": applications}
            question["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def profile(self, user: str) -> Profile | None:
        saved = self._profile(user)
        return profile_from_json(saved) if saved else None

    def save_profile(self, user: str, profile: dict[str, Any]) -> None:
        self._table.put_item(Item={"pk": key(user), "sk": PROFILE, "data": pack(profile)})

    def save_application(self, user: str, name: str, application: dict[str, Any] | None) -> None:
        where = {"pk": key(user), "sk": APPLICATION + name}
        if application is None:
            self._table.delete_item(Key=where)
        else:
            self._table.put_item(Item={**where, "data": pack(application)})

    def _profile(self, user: str) -> dict[str, Any] | None:
        row = self._table.get_item(Key={"pk": key(user), "sk": PROFILE}, ConsistentRead=True).get("Item")
        return unpack(row["data"]) if row else None


def key(user: str) -> str:
    return f"USER#{user}"


def pack(value: dict[str, Any]) -> bytes:
    """Reads and writes are paid by size, and a posting shrinks to about a third."""
    return gzip.compress(json.dumps(value, ensure_ascii=False).encode(), mtime=0)


def unpack(data: Any) -> dict[str, Any]:
    content: dict[str, Any] = json.loads(gzip.decompress(bytes(data)))
    return content
