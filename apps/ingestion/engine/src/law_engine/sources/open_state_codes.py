"""State codes of all 50 states and D.C. from the MayaClerk Open Law edition.

Why a secondary compilation: twelve or so states have no usable official
download, and four (AR, GA, MS, TN) publish their code only through a private
vendor. This edition collects the official files of every state, is
checksummed per section, and may be redistributed with credit. It is NOT
official, and the credit and that fact travel with every row.

Each section's SHA-256 is recomputed here from the fields we received and
compared with the publisher's independent inventory, so a truncated or altered
download cannot load unnoticed."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
from collections.abc import Iterator
from datetime import date
from importlib.resources import files
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from law_engine.model import Jurisdiction, LawRecord, Level, Release, Source
from law_engine.sources.state_supplements import SITES, Supplement

# The edition these rules were checked against. LAW_EDITION loads a newer one.
EDITION = os.environ.get("LAW_EDITION") or "51-jurisdictions-2026-Q4"
BASE = f"https://github.com/mpersinger87/mayaclerk-open-law/releases/download/{EDITION}"
MEMBERS = ("data.jsonl.gz", "sections.jsonl.gz", "MANIFEST.json")

# States whose law is a set of separately named codes, where the hierarchy the
# source gives starts below the code's own name: {"CA": {"PEN": "Penal Code"}}.
_CODE_NAMES: dict[str, dict[str, str]] = json.loads(
    files("law_engine").joinpath("code_names.json").read_text("utf-8")
)


def canonical_hash(row: dict) -> str:
    """The publisher's documented rule: the eleven statutory fields, sorted
    keys, UTF-8, no spaces, no trailing newline."""
    fields = {k: v for k, v in row.items() if k != "edition"}
    raw = json.dumps(fields, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def download(dest: Path, codes: list[str]) -> None:
    """Fetches each jurisdiction's archive and checks it against the
    release's own SHA256SUMS before unpacking the three files we use."""
    codes = [c for c in codes if not all((dest / c / m).exists() for m in MEMBERS)]
    if not codes:
        return
    dest.mkdir(parents=True, exist_ok=True)
    with urlopen(f"{BASE}/SHA256SUMS", timeout=60) as resp:
        sums = {name: digest for digest, name in (line.split(None, 1) for line in resp.read().decode().splitlines())}
    for code in codes:
        archive = dest / f"{code}.zip"
        digest = hashlib.sha256()
        with urlopen(f"{BASE}/{code}.zip", timeout=300) as resp, archive.open("wb") as out:
            while chunk := resp.read(1 << 20):
                out.write(chunk)
                digest.update(chunk)
        if digest.hexdigest() != sums[f"{code}.zip"].strip():
            archive.unlink()
            raise ValueError(f"{code}.zip does not match the published checksum")
        with ZipFile(archive) as zf:
            for member in MEMBERS:
                target = dest / code / member
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(zf.read(member))
        archive.unlink()


def _clean_name(name: str | None) -> str:
    return " ".join((name or "").split())


_LABELLED = re.compile(
    r"^(title|chapter|article|part|subchapter|division|subtitle)\s+([0-9A-Z][\w.:-]*?)[.:]?(?:\s*[-–—]\s*|\s+|$)(.*)$", re.I
)


def _normalise(kind: str, num: str, name: str) -> Level | None:
    """Several states repeat the label inside the name ("TITLE 16 JUVENILE
    PROCEEDINGS"), or give only the label with no number of its own."""
    if kind == "section":  # the section itself; also stale in AR, MS and TN
        return None
    if m := _LABELLED.match(name):
        said_kind, said_num, rest = m[1].lower(), m[2], m[3].strip()
        if not num and (kind == said_kind or kind.startswith("source")):
            kind, num, name = said_kind, said_num, rest
        elif kind == said_kind and (num == said_num or num.endswith("-" + said_num)):
            name = rest
    if num and num.lower().startswith(kind + " "):  # "Act 105 of 2015"
        num = num[len(kind) + 1:]
    return Level(kind, num, name) if num or name else None


def _path(row: dict) -> tuple[Level, ...]:
    levels: list[Level] = []
    if names := _CODE_NAMES.get(row["jurisdiction"]):
        code = row["public_id"].split(":")[1]
        levels.append(Level("code", code, names[code]))
    for h in row["hierarchy"]:
        level = _normalise(h["level"], h["num"] or "", _clean_name(h.get("name")))
        if level is None or (not level.num and any(level.name in (x.num, x.name) for x in levels)):
            continue
        same = next((i for i, x in enumerate(levels) if (x.kind, x.num) == (level.kind, level.num) and level.num), None)
        if same is None:
            levels.append(level)
        elif not levels[same].name:
            levels[same] = level  # Wyoming names a level on a second line
    return tuple(levels)


def _copied_on(manifest: dict) -> date:
    """The day the publisher copied the state's site, in any of the shapes the
    manifests use. With a range, the first day: we never claim to be fresher
    than we are."""
    d = manifest.get("source_retrieved_at")
    if isinstance(d, dict):
        d = d["value"]
    if isinstance(d, list):
        d = min(d)
    if not d:
        note = manifest["source_currency"]
        if m := re.search(r"(?:copied|generated)\s*(\d{4}-\d\d-\d\d)", note):
            d = m[1]
        elif m := re.search(r"copied\s*(November|December)\s*(\d{1,2})\D[^;.]*?(\d{4})", note):
            d = f"{m[3]}-{'11' if m[1] == 'November' else '12'}-{int(m[2]):02d}"
        else:
            raise ValueError(f"{manifest['name']}: no copy date in the manifest")
    return date.fromisoformat(d[:10])


# The menu of Vermont's site, which was copied after the words of 1,066 sections.
_MENU = re.compile(r"\nStatutes\nVermont Statutes Online\nStatutes Search\n.*\Z", re.S)


class OpenStateCodes:
    def __init__(self, root: Path, code: str) -> None:
        self.dir = root / code
        self.code = code
        self.hash_verified = 0
        self.hash_failed = 0
        m = json.loads((self.dir / "MANIFEST.json").read_text("utf-8"))
        self.release = Release(
            source=Source(
                id=f"open-state-codes-{code.lower()}-{m['version'].lower()}",
                name=m["title"],
                publisher=m["publisher"],
                is_official=False,
                url=m["sources"][0],
                license="Statute text: public domain. Compilation: CC BY 4.0",
                attribution=(
                    f"{m['title']} ({m['version']}), compiled by {m['compiler']}, {m['publisher']}. "
                    f"https://doi.org/{m['version_doi']} (CC BY 4.0). Reformatted for this site."
                ),
                retrieved_on=_copied_on(m),
                currency_note=m["source_currency"],
            ),
            jurisdiction=Jurisdiction(code, m["name"], "state"),
            corpus="statutes",
            scope=f"{code}:",
            expected_sections=m["section_count"],
        )
        self.extra: Supplement | None = None
        self.missing: list[str] = []
        if code in SITES:
            held = {row["public_id"].lower(): _path(row) for row in self._rows()}
            self.extra = extra = Supplement(root / f"{code}-statutes", code, held)
            self.missing = extra.missing
            self.release.more_sources = (extra.source,)
            self.release.expected_sections += extra.found + len(extra.missing)

    def _rows(self) -> Iterator[dict]:
        with gzip.open(self.dir / "data.jsonl.gz", "rt", encoding="utf-8") as fh:
            yield from map(json.loads, fh)

    def records(self) -> Iterator[LawRecord]:
        if not self.extra:
            yield from self._ours()
            return
        yield from self.extra.records(None)
        for r in self._ours():
            yield r
            yield from self.extra.records(r.identifier.lower())
        for left in list(self.extra.after):  # those that follow a row that failed its checksum
            yield from self.extra.records(left)

    def _ours(self) -> Iterator[LawRecord]:
        with gzip.open(self.dir / "sections.jsonl.gz", "rt", encoding="utf-8") as fh:
            published = {r["public_id"]: r["sha256"] for r in map(json.loads, fh)}
        for row in self._rows():
            if published.get(row["public_id"]) != canonical_hash(row):
                self.hash_failed += 1
                continue
            self.hash_verified += 1
            heading = _clean_name(row["heading"])
            if heading.endswith(f"§ {row['section_number']}"):
                heading = ""  # South Dakota withholds headings; this is only the citation again
            effective = row["effective_date"]
            yield LawRecord(
                identifier=row["public_id"],
                citation=row["citation"],
                section_number=row["section_number"],
                heading=heading or None,
                text=_MENU.sub("", row["text"]),
                path=_path(row),
                source_url=row["source_url"],
                raw_format="open_state_codes",
                effective_date=date.fromisoformat(effective) if effective else None,
            )
