"""Asks the web API what a browser would ask, and what somebody with bad intentions would."""

import base64
import gzip
import json
from typing import Any

import boto3
import pytest

from coop import aws, site

pytestmark = pytest.mark.usefixtures("services")

PROFILE = {
    "degree": "master",
    "graduation": {"year": 2028, "month": 4},
    "school": "Example University",
    "years_of_experience": 2,
    "wanted_months": {"minimum": 4, "maximum": 8},
    "citizen_or_permanent_resident": False,
}


def ask(route: str, body: Any = None, user: str = "owner") -> tuple[int, dict[str, Any]]:
    """In the shape that API Gateway gives to a function."""
    event = {
        "routeKey": route,
        "requestContext": {"authorizer": {"jwt": {"claims": {"username": user, "sub": "1-2-3"}}}},
        "body": body if isinstance(body, str) else json.dumps(body),
        "isBase64Encoded": False,
    }
    answer = site.api(event, None)
    assert answer["headers"]["cache-control"] == "no-store"
    return answer["statusCode"], json.loads(gzip.decompress(base64.b64decode(answer["body"])))


def application(name: str, notes: str = "") -> dict[str, Any]:
    return {"id": name, "company": "Café Réseau", "notes": notes}


def test_saves_what_changed_and_gives_it_back() -> None:
    assert ask("GET /api/mine") == (200, {"profile": None, "applications": []})
    first, second = application("JOB#lever#a/b#1", "Call Zoë 📞"), application("own#2")
    changes = {"profile": PROFILE, "applications": {first["id"]: first, second["id"]: second}}
    assert ask("POST /api/changes", changes) == (200, {})
    assert ask("GET /api/mine") == (200, {"profile": PROFILE, "applications": [first, second]})

    first = {**first, "notes": "Called"}
    assert ask("POST /api/changes", {"applications": {first["id"]: first, second["id"]: None}})[0] == 200
    assert ask("GET /api/mine") == (200, {"profile": PROFILE, "applications": [first]})


def test_the_same_change_twice_does_no_harm() -> None:
    """A phone that loses the connection does not know if its change arrived, so it sends it again."""
    one = application("own#1")
    for _ in range(2):
        assert ask("POST /api/changes", {"applications": {"own#1": one, "own#gone": None}})[0] == 200
    assert ask("GET /api/mine")[1]["applications"] == [one]


def test_people_never_see_each_other() -> None:
    ask("POST /api/changes", {"profile": PROFILE, "applications": {"own#1": application("own#1")}})
    assert ask("GET /api/mine", user="somebody") == (200, {"profile": None, "applications": []})
    # Naming another person in the request changes nothing.
    ask("POST /api/changes", {"user": "owner", "applications": {"own#1": None}}, user="somebody")
    assert len(ask("GET /api/mine")[1]["applications"]) == 1


def test_the_log_of_sent_emails_is_not_an_application() -> None:
    aws.table().put_item(Item={"pk": "USER#owner", "sk": "SENT#JOB#1", "claimed": "then"})
    assert ask("GET /api/mine")[1]["applications"] == []


def test_reads_more_than_one_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """DynamoDB answers in pages of 1 MB. Letters by chance do not shrink, so these are more than that."""
    import random

    letters = random.Random(1)  # noqa: S311
    for number in range(20):
        notes = base64.b85encode(letters.randbytes(70_000)).decode()
        name = f"own#{number:02}"
        assert ask("POST /api/changes", {"applications": {name: application(name, notes)}})[0] == 200
    assert len(ask("GET /api/mine")[1]["applications"]) == 20


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("{", "not JSON"),
        ("[]", "have to be an object"),
        ({"applications": []}, "have to be an object"),
        ({"applications": {"own#1": {"id": "own#2"}}}, "does not match"),
        ({"applications": {"own#1": "text"}}, "does not match"),
        ({"applications": {"": None}}, "wrong id"),
        ({"applications": {"x" * 501: None}}, "wrong id"),
        ({"applications": {"own#1": application("own#1", "x" * 100_000)}}, "too long"),
        ({"profile": {}}, "profile is wrong"),
        ({"profile": {**PROFILE, "degree": "any"}}, "degree"),
        ({"profile": {**PROFILE, "graduation": {"year": 2028, "month": 13}}}, "month"),
        ({"profile": {**PROFILE, "wanted_months": {"minimum": 8, "maximum": 4}}}, "longest"),
        ({"profile": {**PROFILE, "years_of_experience": True}}, "experience"),
        ({"profile": {**PROFILE, "school": "x" * 201}}, "school"),
        ({"profile": {**PROFILE, "citizen_or_permanent_resident": "no"}}, "citizen"),
    ],
)
def test_refuses_nonsense_and_saves_nothing_of_it(body: Any, reason: str) -> None:
    if isinstance(body, dict) and isinstance(body.get("applications", {}), dict):
        body = {**body, "applications": {"own#good": application("own#good"), **body.get("applications", {})}}
    status, answer = ask("POST /api/changes", body)
    assert status == 400
    assert reason in answer["error"]
    assert ask("GET /api/mine")[1] == {"profile": None, "applications": []}


def test_gives_the_jobs_of_the_last_run() -> None:
    assert ask("GET /api/jobs")[0] == 503
    jobs = {"made_at": "2026-12-30T04:00:00+00:00", "sample": False, "profile": None, "jobs": []}
    boto3.client("s3").put_object(
        Bucket="coop-test", Key=aws.JOBS_KEY, Body=gzip.compress(json.dumps(jobs).encode())
    )
    assert ask("GET /api/jobs") == (200, jobs)


def test_knows_no_other_route() -> None:
    assert ask("DELETE /api/mine")[0] == 404


def test_the_log_has_no_notes_in_it(capsys: pytest.CaptureFixture[str]) -> None:
    ask("POST /api/changes", {"applications": {"own#1": application("own#1", "a secret")}})
    ask("POST /api/changes", {"applications": {"own#1": {"id": "a secret"}}})
    log = capsys.readouterr().out
    assert len(log.splitlines()) == 2
    assert "secret" not in log
