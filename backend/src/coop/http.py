"""A small HTTP client: gzip, ETags, a time limit and a size limit."""

import urllib.error
import urllib.request
import zlib
from dataclasses import dataclass

USER_AGENT = "coop-job-alerts/0.1"
TIMEOUT_SECONDS = 30
MAX_BYTES = 50_000_000


class FetchError(Exception):
    def __init__(self, message: str, *, status: int | None = None, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class Response:
    body: bytes | None
    """None means the page has not changed since the ETag we sent (HTTP 304)."""
    etag: str | None


def get(
    url: str, etag: str | None = None, *, timeout: float = TIMEOUT_SECONDS, max_bytes: int = MAX_BYTES
) -> Response:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "gzip"}
    if etag:
        headers["If-None-Match"] = etag
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 - callers build the URL from a fixed host
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            raw = response.read(max_bytes + 1)
            if response.headers.get("Content-Encoding") == "gzip":
                raw = _gunzip(raw, max_bytes)
            if len(raw) > max_bytes:
                raise FetchError(f"{url} is larger than {max_bytes} bytes")
            return Response(body=raw, etag=response.headers.get("ETag"))
    except urllib.error.HTTPError as error:
        with error:
            if error.code == 304:
                return Response(body=None, etag=error.headers.get("ETag") or etag)
            wait = error.headers.get("Retry-After", "")
            raise FetchError(
                f"{url} answered {error.code}",
                status=error.code,
                retry_after=int(wait) if wait.isdecimal() else None,
            ) from error
    except (OSError, zlib.error) as error:
        raise FetchError(f"{url} failed: {error}") from error


def _gunzip(raw: bytes, max_bytes: int) -> bytes:
    """Stops one byte past the limit, so a tiny file cannot unpack into gigabytes."""
    unpacker = zlib.decompressobj(wbits=zlib.MAX_WBITS | 16)
    body = unpacker.decompress(raw, max_bytes + 1)
    if len(body) <= max_bytes and not unpacker.eof:
        raise zlib.error("the gzip data is cut off")
    return body
