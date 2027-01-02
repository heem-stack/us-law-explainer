"""Splits a law into the parts a reader needs together, so a model rewrites and
checks a little at a time.

A part always ends where a sentence ends: a rule cut off from its conditions
("a person may use force if ...; and") would say something the law does not."""

import re

SHORT = 700  # characters that are kept together without looking further
LONG = 1800  # an either/or list longer than this is cut, and its opening words repeated

_MARK = re.compile(r"^\s*(?:§\s*\S+\s*)?(\(\w{1,4}\)|[A-Z]\.|\d{1,2}\.)(?=[\s(])")
_LABEL = re.compile(r"^\s*((?:\(\w{1,4}\)\s*)+|[A-Z]\.|\d{1,2}\.)(?=[\s(\w])")
_ABBREVIATION = re.compile(
    r"(?:\b(?:s|ss|Sec|No|Art|art|ch|subd|par|pt|U\.S|v|et seq|c|cl|St|Stat|Ann|Code|R\.S|Rev|Dr|Mr|Ms|Inc|Co)\.|\b[A-Z]\.)$")
_OPENS_A_LIST = re.compile(r"(?::|—|\bif|\bfollowing|\bthat)$")
_ENDS_A_SENTENCE = re.compile(r"[.!?][”\"’')\]]*$")
# Publishers' notes on a law's history are not part of the law.
_NOTE = re.compile(r"Note:|Section\s\w+\.$|History:")
# Some publishers' text runs on from item to item: "...as follows: 1.A person ... or b.The unit ...".
_RUN_ON_ITEM = re.compile(r"(?:(?<=[.;:])|(?<=[.;:]\s)|(?<=; and )|(?<=; or ))(?=(?:\d{1,2}|[a-z])\.[A-Z])")
_HISTORY = re.compile(r"\s*\[(?:\d{4} c\.|Amended|Formerly|L\. ?\d{4}|Added)[^\]]*\]\s*$")


def label(part: str) -> str:
    """The part's own "(a)" or "2.", so that "subsection (a)" elsewhere can be followed."""
    found = _LABEL.match(part)
    return found[1].strip() if found else ""


def _level(line: str) -> str | None:
    found = _MARK.match(line)
    if not found:
        return None
    mark = found[1].strip("().")
    return "1" if mark.isdigit() else "a" if mark.islower() else "A"


def _inside_quotation(before: str) -> bool:
    return before.count("“") > before.count("”") or before.count('"') % 2 == 1


def _sentences(text: str) -> list[str]:
    found, start = [], 0
    balanced = not _inside_quotation(text)
    for end in re.finditer(r"\.[”\"’')]*\s+(?=[A-Z(“\"])", text):
        # The words a sign must show ("Dangerous. Keep Away") can hold a full stop.
        if balanced and _inside_quotation(text[start:end.end()]):
            continue
        if not _ABBREVIATION.search(text[start:end.start() + 1]):
            found.append(text[start:end.end()].strip())
            start = end.end()
    return [s for s in (*found, text[start:].strip()) if s]


def _pack(pieces: list[str], glue: str, may_cut=lambda last: True) -> list[str]:
    packed: list[list[str]] = [[]]
    for piece in pieces:
        size = len(glue.join(packed[-1])) if glue == " " else sum(map(len, packed[-1]))
        if packed[-1] and size + len(piece) > SHORT and may_cut(packed[-1][-1]):
            packed.append([])
        packed[-1].append(piece)
    return [glue.join(p) for p in packed]


def _lines(text: str, heading: str) -> list[str]:
    text = re.sub(r"\n\s*\[\d[\w.-]*, added \d{4}[^\]]*\]\s*$", "", text)  # Idaho's history note
    text = re.sub(r"''|``", '"', text.replace("\r", ""))  # how some publishers write quotation marks
    if re.match(r"\s*1\.[A-Z]", text):
        text = _RUN_ON_ITEM.sub("\n", text)
        text = re.sub(r"(?m)^\s*(\d{1,2}|[a-z])\.(?=[A-Z])", r"\1. ", text)
    text = re.sub(r"(?<=[\w,;)\"])\n(?=[a-z\"“])", " ", text)  # lines broken in mid-sentence
    text = re.sub(r"(\b[A-Z]\.S\.|§|\b(?:[Ss]ections?|under|and|or|to))\n(?=\d+[A-Z]?[-:.]\d)", r"\1 ", text)  # "W.S." / "23-2-306"
    text = re.sub(r"(?m)^(\(\w+\))\s*\n", r"\1 ", text)
    text = re.sub(r"\b(The|Any|As)\n", r"\1 ", text)
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    plain = lambda s: re.sub(r"\W", "", s.lower())  # noqa: E731
    if len(lines) > 1 and heading and plain(heading)[:40] in plain(lines[0]) and len(lines[0]) < len(heading) + 40:
        lines = lines[1:]
    if lines:
        lines[0] = re.sub(r"^Section\s\w+\.\s+(?=\S)", "", lines[0])
    return [_HISTORY.sub("", line) for line in lines if not _NOTE.match(line)]


def split(text: str, heading: str = "") -> list[str]:
    lines = _lines(text, heading)
    top = next((level for line in lines if (level := _level(line))), None)

    groups: list[list[str]] = []
    for line in lines:
        previous = groups[-1][-1].rstrip() if groups else ""
        starts = _level(line) == top if top else bool(re.search(r"[.;]$", previous))
        if not groups or (starts and not previous.endswith((":", "—", "--"))):
            groups.append([line])
        else:
            groups[-1].append(line)

    whole: list[list[str]] = []
    for group in groups:
        before = whole[-1] if whole else None
        title = before and len(before) == 1 and len(before[0]) < 70
        if before and not title and not _ENDS_A_SENTENCE.search(before[-1]):
            before += group
        elif before and top and not _level(before[0]) and re.search(r":$" if top != "1" else r"(?::|—|\bfollowing \w+:?)$", before[0]):
            before += group  # items, each with its own full stop, under one opening line ("Nothing in this article shall:")
        else:
            whole.append(list(group))

    parts: list[str] = []
    for group in whole:
        joined = "\n".join(group)
        opening = next((i for i, line in enumerate(group) if _OPENS_A_LIST.search(line)), None)
        if len(joined) <= SHORT:
            parts.append(joined)
        elif len(group) == 1:
            parts += _pack(_sentences(joined), " ")
        elif opening is None:
            parts += _pack(group, "\n", may_cut=lambda last: bool(_ENDS_A_SENTENCE.search(last)))
        elif len(joined) <= LONG or any(re.search(r"\band$", line) for line in group[opening:]):
            parts.append(joined)  # every item counts, so they stay together
        else:
            head, items = group[:opening + 1], group[opening + 1:]
            level, held = _level(items[0]) if items else None, []
            for item in items:
                if held and sum(map(len, held)) + len(item) > LONG * 0.6 and level and _level(item) == level:
                    parts.append("\n".join(head + held))
                    held = []
                held.append(item)
            parts.append("\n".join(head + held))

    # A title on its own, such as "(b) Exceptions", belongs to what follows.
    joined_parts: list[str] = []
    for part in parts:
        if joined_parts and len(joined_parts[-1]) < 60 and not re.search(r"[.;]$", joined_parts[-1]):
            joined_parts[-1] += "\n" + part
        else:
            joined_parts.append(part)
    return joined_parts
