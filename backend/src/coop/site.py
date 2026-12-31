"""The function behind the private web app.

    GET  /api/jobs     every open job, as the last email run saw them
    GET  /api/mine     your profile and the jobs you follow
    POST /api/changes  saves what you changed

API Gateway checks the login before this runs. The person is always the one in the checked login, and never
somebody that the request names.
"""

import base64
import gzip
import json
import os
from typing import Any

from coop.aws import JOBS_KEY, Event, client, log, table
from coop.people import MAX_ID, People
from coop.profile import profile_from_json

MAX_APPLICATION = 100_000
"""Characters. A long posting has about 10,000, so this leaves a lot of room for notes."""


class BadRequest(Exception):
    """The request makes no sense. The message goes back to the browser."""


def api(event: Event, _context: object) -> Event:
    user = event["requestContext"]["authorizer"]["jwt"]["claims"]["username"]
    route = event["routeKey"]
    try:
        if route == "GET /api/jobs":
            return _jobs()
        people = People(table())
        if route == "GET /api/mine":
            return _answer(200, people.load(user))
        if route == "POST /api/changes":
            profile, applications = read_changes(_body(event))
            if profile is not None:
                people.save_profile(user, profile)
            for name, application in applications.items():
                people.save_application(user, name, application)
            log(saved=len(applications), profile=profile is not None)
            return _answer(200, {})
    except BadRequest as error:
        log(refused=str(error))
        return _answer(400, {"error": str(error)})
    return _answer(404, {"error": "There is nothing here"})


def read_changes(body: str) -> tuple[dict[str, Any] | None, dict[str, dict[str, Any] | None]]:
    """Returns the profile, if it changed, and the changed applications. None means that one was removed."""
    try:
        data = json.loads(body)
    except ValueError:
        raise BadRequest("This is not JSON") from None
    if not isinstance(data, dict):
        raise BadRequest("Changes have to be an object")
    profile, applications = data.get("profile"), data.get("applications", {})
    if profile is not None:
        try:
            profile_from_json(profile)
        except ValueError as error:
            raise BadRequest(f"The profile is wrong: {error}") from None
    if not isinstance(applications, dict):
        raise BadRequest("Applications have to be an object")
    for name, application in applications.items():
        if not 0 < len(name.encode()) <= MAX_ID:
            raise BadRequest("An application has a wrong id")
        if application is None:
            continue
        if not isinstance(application, dict) or application.get("id") != name:
            raise BadRequest("An application does not match its id")
        if len(json.dumps(application, ensure_ascii=False)) > MAX_APPLICATION:
            raise BadRequest("An application is too long")
    return profile, applications


def _jobs() -> Event:
    s3 = client("s3")
    try:
        body = s3.get_object(Bucket=os.environ["BUCKET"], Key=JOBS_KEY)["Body"].read()
    except s3.exceptions.NoSuchKey:
        return _answer(503, {"error": "No job was collected yet"})
    return _packed(200, body)


def _body(event: Event) -> str:
    body: str = event.get("body") or ""
    if not event.get("isBase64Encoded"):
        return body
    try:
        return base64.b64decode(body).decode()
    except ValueError:
        raise BadRequest("This is not text") from None


def _answer(status: int, content: dict[str, Any]) -> Event:
    return _packed(status, gzip.compress(json.dumps(content, ensure_ascii=False).encode()))


def _packed(status: int, body: bytes) -> Event:
    return {
        "statusCode": status,
        "headers": {
            "content-type": "application/json",
            "content-encoding": "gzip",
            "cache-control": "no-store",
        },
        "isBase64Encoded": True,
        "body": base64.b64encode(body).decode(),
    }
