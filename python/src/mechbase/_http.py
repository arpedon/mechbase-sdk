from __future__ import annotations

import functools
import math
import os
import time
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

import httpx

from .errors import (
    AuthError,
    ConflictError,
    MechbaseError,
    NotFoundError,
    PayloadTooLargeError,
    ValidationError,
)

MAX_RETRIES = 5
# The API allows 300 requests a minute and 5000 an hour: a 429 from the minute window asks for up to
# ~60 s, so a bulk job waits it out; a longer wait (the hourly window) fails fast with the server's message.
MAX_WAIT = 60.0
# A GET/HEAD answered 502/503/504 (a deploy, a proxy hiccup) is retried this many times.
BUSY_RETRIES = 2
BUSY = (502, 503, 504)


def _retry_after(response: httpx.Response) -> float | None:
    try:
        wait = float(response.headers["Retry-After"])
    except (KeyError, ValueError):
        return None
    return max(0.0, wait) if math.isfinite(wait) else None


def _zone_name(name: str) -> str | None:
    """`name` as a canonical IANA zone, or None when it is not one (a POSIX rule such as "UTC0", junk)."""
    for prefix in ("posix/", "right/"):  # tzdata's alternate trees hold the same names
        name = name.removeprefix(prefix)
    if not name or name.startswith("/") or ".." in name:
        return None
    try:
        ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError):
        return None
    # A case-insensitive filesystem (macOS) opens "europe/athens" too: send the zone's own spelling.
    known = _known_zones()
    return known.get(name.lower(), name if not known else None)


@functools.cache
def _known_zones() -> dict[str, str]:
    return {z.lower(): z for z in available_timezones()}  # ~50 ms: once per process


def local_timezone() -> str | None:
    """The machine's IANA zone (TZ, else /etc/localtime's target), or None when it can't be told.

    ponytail: no Windows lookup (no stdlib API); pass timezone= there.
    """
    zone = _zone_name(os.environ.get("TZ", "").lstrip(":"))
    if zone:
        return zone
    try:
        target = os.path.realpath("/etc/localtime")
    except OSError:
        return None
    _, sep, name = target.partition("zoneinfo/")
    return _zone_name(name) if sep else None


def _seekable(f) -> bool:
    try:
        return bool(f.seekable())
    except Exception:
        return False


def _streams(files) -> list:
    """File-like objects in a httpx `files` arg (a retry must rewind them)."""
    items = files.values() if isinstance(files, dict) else [v for _, v in files or []]
    out = []
    for v in items:
        v = v[1] if isinstance(v, tuple) else v
        if hasattr(v, "read"):
            out.append(v)
    return out


class HttpClient:
    def __init__(self, *, token: str | None, base_url: str, timeout: float = 30.0, sleep=time.sleep,
                 max_retries: int = MAX_RETRIES, timezone: str | None = None, on_wait=None):
        """max_retries: how many times a 429 is retried (0 turns retrying off, the 502/503/504 retry too).
        timezone: IANA zone sent as X-Timezone ("today" on the server); None = this machine's, "" = none.
        on_wait: called as on_wait(status, seconds) before each retry's sleep (e.g. to tell a user why)."""
        self._sleep = sleep
        self._max_retries = max(0, max_retries)
        self._on_wait = on_wait
        headers = {
            "User-Agent": "mechbase-python/0.2",
            "Accept": "application/json",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        zone = local_timezone() if timezone is None else timezone
        if zone:
            headers["X-Timezone"] = zone
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers=headers,
            timeout=timeout,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: Any = None,
        data: dict | None = None,
        files: dict | list | None = None,
        headers: dict | None = None,
        raw: bool = False,
    ) -> Any:
        response = self._send(method, path, params=params, json=json, data=data, files=files, headers=headers)
        if raw and 200 <= response.status_code < 300:
            return response.content
        return self._handle(response)

    def post_with_status(self, path: str, *, json: Any = None) -> tuple[Any, int]:
        """POST that also hands back the status code, for creates that answer 201 or 200."""
        response = self._send("POST", path, json=json)
        return self._handle(response), response.status_code

    def conditional(self, path: str, *, etag: str | None = None, params: dict | None = None):
        """GET with If-None-Match: (body, etag), or (None, etag) when the server answers 304."""
        response = self._send("GET", path, params=params, headers={"If-None-Match": etag} if etag else None)
        if response.status_code == 304:
            return None, response.headers.get("ETag") or etag
        return self._handle(response), response.headers.get("ETag")

    def _send(self, method, path, *, params=None, json=None, data=None, files=None, headers=None) -> httpx.Response:
        streams = _streams(files)
        starts = [f.tell() for f in streams if _seekable(f)]
        retryable = len(starts) == len(streams)
        throttled = 0
        busy_left = BUSY_RETRIES if self._max_retries and method.upper() in ("GET", "HEAD") else 0
        while True:
            response = self._client.request(
                method,
                path,
                params=params,
                json=json,
                data=data,
                files=files,
                headers=headers,
            )
            status = response.status_code
            wait = _retry_after(response)
            if status == 429 and retryable and throttled < self._max_retries:
                # The server throttles before doing any work, so a retry is safe for every method.
                if wait is None:
                    wait = 2.0**throttled
                if wait > MAX_WAIT:
                    # Fail fast rather than stall for minutes; the error's retry_after lets the caller wait.
                    self._handle(
                        response, note=f" (the server asked to wait {wait:g} s, over the {MAX_WAIT:g} s retry cap)"
                    )
                throttled += 1
            elif status in BUSY and busy_left:
                # Only reads: a POST that hit a 502 may have been done already.
                if wait is None:
                    wait = 0.5 * 2.0 ** (BUSY_RETRIES - busy_left)
                if wait > MAX_WAIT:
                    break
                busy_left -= 1
            else:
                break
            if self._on_wait:
                self._on_wait(status, wait)
            self._sleep(wait)
            for f, pos in zip(streams, starts):
                f.seek(pos)
        return response

    def stream_to(self, path: str, dest, *, params: dict | None = None) -> int:
        """GET `path` into the file `dest` chunk by chunk, not held in memory (no retry). Returns bytes written."""
        with self._client.stream("GET", path, params=params) as response:
            if not 200 <= response.status_code < 300:
                response.read()
                self._handle(response)
            written = 0
            part = f"{dest}.part"  # a dropped connection must not leave a short file under the real name
            with open(part, "wb") as fh:
                for chunk in response.iter_bytes():
                    written += fh.write(chunk)
        os.replace(part, dest)
        return written

    @staticmethod
    def _handle(response: httpx.Response, note: str = "") -> Any:
        if response.status_code == 204:
            return None
        try:
            body = response.json()
        except Exception:
            body = response.text

        if 200 <= response.status_code < 300:
            return body

        detail = body.get("detail") if isinstance(body, dict) else str(body)
        message = f"{response.status_code} {detail}{note}"
        if response.status_code in (401, 403):
            raise AuthError(message, status=response.status_code, body=body)
        if response.status_code == 404:
            raise NotFoundError(message, status=response.status_code, body=body)
        if response.status_code == 422:
            raise ValidationError(message, status=response.status_code, body=body)
        if response.status_code == 409:
            raise ConflictError(message, status=response.status_code, body=body)
        if response.status_code == 413:
            raise PayloadTooLargeError(message, status=response.status_code, body=body)
        retry_after = _retry_after(response) if response.status_code == 429 else None
        raise MechbaseError(message, status=response.status_code, body=body, retry_after=retry_after)
