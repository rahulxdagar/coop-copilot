import gzip
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from coop import http
from coop.http import FetchError

BODY = b'{"jobs": []}' * 100


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        match self.path:
            case "/board" if self.headers["If-None-Match"] == '"v1"':
                self.answer(304, b"")
            case "/board":
                self.answer(200, gzip.compress(BODY), {"ETag": '"v1"', "Content-Encoding": "gzip"})
            case "/busy":
                self.answer(429, b"", {"Retry-After": "7"})
            case "/cut-off":
                self.answer(200, gzip.compress(BODY)[:-12], {"Content-Encoding": "gzip"})
            case _:
                self.answer(404, b"")

    def answer(self, status: int, body: bytes, headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture(scope="module")
def site() -> Iterator[str]:
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}).start()
        yield f"http://127.0.0.1:{server.server_port}"
        server.shutdown()


def test_unpacks_gzip_and_returns_the_etag(site: str) -> None:
    response = http.get(f"{site}/board")
    assert response.body == BODY
    assert response.etag == '"v1"'


def test_unchanged_page_has_no_body_and_keeps_its_etag(site: str) -> None:
    response = http.get(f"{site}/board", etag='"v1"')
    assert response.body is None
    assert response.etag == '"v1"'


def test_busy_server_says_how_long_to_wait(site: str) -> None:
    with pytest.raises(FetchError) as caught:
        http.get(f"{site}/busy")
    assert (caught.value.status, caught.value.retry_after) == (429, 7)


def test_missing_page(site: str) -> None:
    with pytest.raises(FetchError, match="answered 404"):
        http.get(f"{site}/nothing")


def test_small_download_that_unpacks_too_large_is_refused(site: str) -> None:
    assert len(gzip.compress(BODY)) < 200 < len(BODY)
    with pytest.raises(FetchError, match="larger than 200 bytes"):
        http.get(f"{site}/board", max_bytes=200)


def test_cut_off_download_is_an_error_not_a_short_page(site: str) -> None:
    with pytest.raises(FetchError, match="cut off"):
        http.get(f"{site}/cut-off")


def test_unreachable_server_is_a_fetch_error() -> None:
    with pytest.raises(FetchError, match="failed"):
        http.get("http://127.0.0.1:1/")
