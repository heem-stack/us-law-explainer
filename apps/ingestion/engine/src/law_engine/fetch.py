"""Downloads from official sites, politely: one request at a time per caller,
a cached copy when we have one, and patient retries when a site is busy."""

from __future__ import annotations

import time
from pathlib import Path

import httpx

# Some government sites refuse unknown clients; this names the kind of client
# and nothing about who runs it.
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; law-engine)"}


def fetch(url: str, dest: Path, *, attempts: int = 6, accept: str = "*/*",
          fresh: bool = False) -> Path:
    """Returns dest, downloading it if absent (always if `fresh`: pages that
    say which release is current). The file appears only whole."""
    if dest.exists() and not fresh:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".part")
    for attempt in range(1, attempts + 1):
        try:
            with httpx.stream("GET", url, headers=_HEADERS | {"Accept": accept}, timeout=120, follow_redirects=True) as r:
                r.raise_for_status()
                with partial.open("wb") as out:
                    for chunk in r.iter_bytes():
                        out.write(chunk)
            return partial.replace(dest)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500 and exc.response.status_code != 429 or attempt == attempts:
                raise
        except httpx.TransportError:
            if attempt == attempts:
                raise
        time.sleep(min(2**attempt, 30))
    raise AssertionError("unreachable")
