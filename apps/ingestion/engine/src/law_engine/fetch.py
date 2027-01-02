"""Downloads from official sites, politely: one request at a time per caller,
a cached copy when we have one, and patient retries when a site is busy."""

from __future__ import annotations

import io
import ssl
import time
from collections.abc import Mapping
from functools import cache
from pathlib import Path

import httpx

# Some government sites refuse unknown clients; this names the kind of client
# and nothing about who runs it.
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; law-engine)"}


@cache
def _trust() -> ssl.SSLContext:
    """The usual certificate checks, all of them. Some sites leave out the
    certificate between their own and the root we trust (ftp.ilga.gov does);
    certificates/ holds those, as their issuers publish them."""
    context = httpx.create_ssl_context()
    for file in sorted((Path(__file__).parent / "certificates").glob("*.pem")):
        context.load_verify_locations(file)
    return context


def fetch(url: str, dest: Path, *, attempts: int = 6, accept: str = "*/*",
          fresh: bool = False, body: object = None, headers: Mapping[str, str] = {}) -> Path:
    """Returns dest, downloading it if absent (always if `fresh`: pages that
    say which release is current). The file appears only whole. Some sites take
    the question for a page as a small JSON `body` instead of in its address."""
    if dest.exists() and not fresh:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".part")
    longest = attempts + 4  # a site that doesn't answer at all may be back in ten minutes
    for attempt in range(1, longest + 1):
        wait = 30
        try:
            with httpx.stream("GET" if body is None else "POST", url, json=body, headers={**_HEADERS, "Accept": accept, **headers},
                              timeout=120, follow_redirects=True, verify=_trust()) as r:
                r.raise_for_status()
                with partial.open("wb") as out:
                    for chunk in r.iter_bytes():
                        out.write(chunk)
            return partial.replace(dest)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500 and exc.response.status_code != 429 or attempt >= attempts:
                raise
        except httpx.TransportError:
            if attempt == longest:
                raise
            wait = 120
        time.sleep(min(2**attempt, wait))
    raise AssertionError("unreachable")


class RemoteFile(io.RawIOBase):
    """A file on a web server, read a range at a time: for taking a little out
    of a large archive. Read it through a BufferedReader."""

    def __init__(self, url: str) -> None:
        self._url, self._at = url, 0
        self._client = httpx.Client(headers=_HEADERS, timeout=120)
        head = self._client.head(url)
        head.raise_for_status()
        self._size = int(head.headers["content-length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        self._at = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self._at, io.SEEK_END: self._size}[whence]
        return self._at

    def readinto(self, buffer) -> int:
        if self._at >= self._size:
            return 0
        last = min(self._at + len(buffer), self._size) - 1
        for attempt in range(1, 7):
            try:
                r = self._client.get(self._url, headers={"Range": f"bytes={self._at}-{last}"})
                r.raise_for_status()
                break
            except httpx.TransportError:
                if attempt == 6:
                    raise
                time.sleep(min(2**attempt, 30))
        if r.status_code != 206:
            raise OSError(f"{self._url} does not serve parts of the file")
        buffer[: len(r.content)] = r.content
        self._at += len(r.content)
        return len(r.content)
