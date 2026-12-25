"""Compares our loaded DC code, which came from a republisher, with the DC
Council's own XML: an accuracy check the republisher has no hand in.

    git clone --depth 1 https://github.com/DCCouncil/law-xml-codified
    python scripts/compare_dc.py law-xml-codified

Only letters and digits are compared, so spacing, dashes and quote styles do
not count. The two copies have different dates; a changed law shows up as a
difference and is not an error by itself."""

import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import psycopg
from lxml import etree

from law_engine.cli import dsn

NOT_TEXT = {"annotations", "meta", "annoGroup"}


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.lower())


def official(root: Path) -> dict[str, tuple[str, list[str]]]:
    out = {}
    for path in (root / "us/dc/council/code/titles").glob("*/sections/*.xml"):
        el = etree.parse(str(path)).getroot()
        for drop in list(el.iter(*(f"{{*}}{t}" for t in NOT_TEXT))):
            drop.getparent().remove(drop)
        if (reason := el.findtext("{*}reason")) is not None:
            continue  # repealed, expired, transferred: no law in it
        number, heading = el.findtext("{*}num"), el.findtext("{*}heading") or ""
        body = [t for c in el if isinstance(c.tag, str) and not c.tag.endswith(("}num", "}heading")) for t in c.itertext()]
        if text := words(" ".join(body)):
            out[number] = (heading, text)
    return out


def main() -> None:
    theirs = official(Path(sys.argv[1]))
    with psycopg.connect(dsn()) as conn:
        ours = {n: words(t) for n, t in conn.execute(
            """SELECT n.section_number, v.raw_text FROM law_search ls JOIN code_node n ON n.id = ls.code_node_id
               JOIN statute_version v ON v.id = ls.statute_version_id JOIN jurisdiction j ON j.id = ls.jurisdiction_id
               WHERE j.name = 'District of Columbia'""")}
    both = theirs.keys() & ours.keys()
    result: Counter[str] = Counter()
    worst = []
    for n in both:
        a, b = theirs[n][1], ours[n]
        if "".join(a) == "".join(b):
            result["identical"] += 1
            continue
        score = SequenceMatcher(None, a, b, autojunk=False).ratio() if len(a) * len(b) < 4_000_000 else \
            1 - sum(((Counter(a) - Counter(b)) + (Counter(b) - Counter(a))).values()) / (len(a) + len(b))
        result["over 95% the same" if score > 0.95 else "50% to 95%" if score > 0.5 else "under 50%"] += 1
        worst.append((score, n))
    print(f"official sections with text: {len(theirs):,}; ours: {len(ours):,}; in both: {len(both):,}")
    for name, count in result.most_common():
        print(f"  {name}: {count:,} ({count / len(both):.1%})")
    print("only in the official copy:", sorted(theirs.keys() - ours.keys())[:15], len(theirs.keys() - ours.keys()))
    print("only in ours:", sorted(ours.keys() - theirs.keys())[:15], len(ours.keys() - theirs.keys()))
    print("least alike:", [(n, round(s, 2)) for s, n in sorted(worst)[:15]])


if __name__ == "__main__":
    main()
