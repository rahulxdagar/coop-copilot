"""Runs the private web app on this computer, without AWS: http://localhost:8787

    cd infra && npm run synth        for the security headers
    cd web && npm run build:private
    cd backend && uv run python scripts/local_site.py

The web app, the function behind it and the security headers are the real ones. moto imitates the storage in
memory, and a small server imitates the login page of Cognito. So it starts empty and forgets everything.
"""

import base64
import gzip
import hashlib
import json
import mimetypes
import os
import secrets
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

import boto3
from moto import mock_aws

from coop import aws, site
from coop.people import OWNER

ROOT = Path(__file__).parents[2]
FILES = ROOT / "web" / "dist-private"
TEMPLATE = ROOT / "infra" / "cdk.out" / "CoopSite.template.json"
REAL_JOBS = ROOT / "backend" / ".local" / "web.json"
DEMO_JOBS = ROOT / "web" / "public" / "data" / "jobs.json"
SITE, LOGIN = "http://localhost:8787", "http://localhost:8788"
CLIENT = "local"
ROUTES = {("GET", "/api/jobs"), ("GET", "/api/mine"), ("POST", "/api/changes")}

codes: dict[str, str] = {}
"""Each code of the login page, with the challenge that came with the question."""
refresh_tokens: set[str] = set()
access_tokens: set[str] = set()


class Server(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        # The address can have a code in it, so only the first part of it is shown.
        print(self.command, self.path.split("?")[0], args[1] if len(args) > 1 else "", flush=True)

    def answer(self, status: int, body: bytes = b"", **headers: str) -> None:
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self) -> str:
        return self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()


class Site(Server):
    """What CloudFront and API Gateway do."""

    policy = ""

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path.startswith("/api/"):
            return self.api(path)
        if path == "/config.json":
            return self.file(json.dumps({"login": LOGIN, "client": CLIENT}).encode(), path)
        file = (FILES / (path.lstrip("/") or "index.html")).resolve()
        if not file.is_relative_to(FILES) or not file.is_file():
            return self.answer(403)
        return self.file(file.read_bytes(), file.name)

    def do_POST(self) -> None:
        self.api(urlsplit(self.path).path)

    def file(self, body: bytes, name: str) -> None:
        kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self.answer(
            200, body, Content_Type=kind, Content_Security_Policy=self.policy, Cache_Control="no-cache"
        )

    def api(self, path: str) -> None:
        body = self.body()
        if (self.command, path) not in ROUTES:
            return self.answer(404, b'{"message":"Not Found"}')
        if self.headers.get("Authorization", "").removeprefix("Bearer ") not in access_tokens:
            return self.answer(401, b'{"message":"Unauthorized"}')
        event = {
            "routeKey": f"{self.command} {path}",
            "requestContext": {"authorizer": {"jwt": {"claims": {"username": OWNER}}}},
            "body": body,
        }
        answer = site.api(event, None)
        headers = {name.replace("-", "_"): value for name, value in answer["headers"].items()}
        return self.answer(answer["statusCode"], base64.b64decode(answer["body"]), **headers)


class Login(Server):
    """What Cognito does. Any password is fine."""

    def do_GET(self) -> None:
        address = urlsplit(self.path)
        question = dict(parse_qsl(address.query))
        if question.get("client_id") != CLIENT:
            return self.answer(400, b"Unknown client")
        if address.path == "/logout" and question.get("logout_uri") == f"{SITE}/":
            return self.answer(302, Location=f"{SITE}/")
        is_right = (
            address.path == "/oauth2/authorize"
            and question.get("redirect_uri") == f"{SITE}/"
            and question.get("response_type") == "code"
            and question.get("code_challenge_method") == "S256"
        )
        if not is_right:
            return self.answer(400, b"Wrong question")
        page = f"""<!doctype html><title>Log in</title><h1>Imitated login page</h1>
            <form method="post" action="/login?{address.query}"><button>Log in as {OWNER}</button></form>"""
        return self.answer(200, page.encode(), Content_Type="text/html")

    def do_POST(self) -> None:
        address = urlsplit(self.path)
        if address.path == "/login":
            question = dict(parse_qsl(address.query))
            codes[code := secrets.token_urlsafe()] = question["code_challenge"]
            back = urlencode({"code": code, "state": question["state"]})
            return self.answer(302, Location=f"{SITE}/?{back}")
        form = dict(parse_qsl(self.body()))
        if address.path == "/oauth2/revoke":
            refresh_tokens.discard(form["token"])
            return self.answer(200)
        if form.get("grant_type") == "authorization_code":
            hashed = hashlib.sha256(form["code_verifier"].encode()).digest()
            challenge = base64.urlsafe_b64encode(hashed).decode().rstrip("=")
            is_right = codes.pop(form["code"], None) == challenge
        else:
            is_right = form.get("refresh_token") in refresh_tokens
        if not is_right:
            return self.answer(400, b'{"error":"invalid_grant"}', Access_Control_Allow_Origin="*")
        claims = base64.urlsafe_b64encode(json.dumps({"sub": "local-owner"}).encode()).decode().rstrip("=")
        access_tokens.add(token := f"e30.{claims}.{secrets.token_urlsafe()}")
        tokens: dict[str, Any] = {"access_token": token, "expires_in": 3600, "token_type": "Bearer"}
        if form["grant_type"] == "authorization_code":
            refresh_tokens.add(refresh := secrets.token_urlsafe())
            tokens["refresh_token"] = refresh
        return self.answer(
            200, json.dumps(tokens).encode(), Content_Type="application/json", Access_Control_Allow_Origin="*"
        )


def read_policy() -> str:
    """The Content-Security-Policy that AWS will send, with the login address of this computer."""
    resources = json.loads(TEMPLATE.read_text())["Resources"].values()
    (headers,) = [one for one in resources if one["Type"] == "AWS::CloudFront::ResponseHeadersPolicy"]
    config = headers["Properties"]["ResponseHeadersPolicyConfig"]["SecurityHeadersConfig"]
    before, _, after = config["ContentSecurityPolicy"]["ContentSecurityPolicy"]["Fn::Join"][1]
    policy: str = before.removesuffix("https://") + LOGIN + after[after.index(";") :]
    return policy


def make_storage() -> None:
    region = "ca-central-1"
    os.environ |= {"AWS_DEFAULT_REGION": region, "BUCKET": "local", "TABLE": "local"}
    s3 = boto3.client("s3")
    s3.create_bucket(Bucket="local", CreateBucketConfiguration={"LocationConstraint": "ca-central-1"})
    source = REAL_JOBS if REAL_JOBS.exists() else DEMO_JOBS
    jobs = json.loads(source.read_text(encoding="utf-8")) | {"sample": False, "profile": None}
    jobs["made_at"] = datetime.now(UTC).isoformat()
    s3.put_object(Bucket="local", Key=aws.JOBS_KEY, Body=gzip.compress(json.dumps(jobs).encode()))
    boto3.client("dynamodb").create_table(
        TableName="local",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
        AttributeDefinitions=[{"AttributeName": name, "AttributeType": "S"} for name in ("pk", "sk")],
        BillingMode="PAY_PER_REQUEST",
    )


def main() -> None:
    for needed in (FILES / "index.html", TEMPLATE):
        if not needed.exists():
            raise SystemExit(
                f"{needed.relative_to(ROOT)} is missing. The start of this file says how to make it."
            )
    os.environ |= {"AWS_ACCESS_KEY_ID": "local", "AWS_SECRET_ACCESS_KEY": "local"}
    Site.policy = read_policy()
    with mock_aws():
        make_storage()
        login = ThreadingHTTPServer(("127.0.0.1", 8788), Login)
        threading.Thread(target=login.serve_forever, daemon=True).start()
        print(f"The private web app: {SITE}", flush=True)
        ThreadingHTTPServer(("127.0.0.1", 8787), Site).serve_forever()


if __name__ == "__main__":
    main()
