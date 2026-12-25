"""Readable text from nested legal XML, keeping every word.

The older parsers read chosen child tags and so lost whatever sat in any
other: tables, extracts, list items, nested paragraphs. This walks everything
and drops only what the caller names."""

from __future__ import annotations

import re

from lxml import etree

_SPACE = re.compile(r"[ \t\r\f\v\u00a0\u2009\u202f]+")
_NEWLINES = re.compile(r" ?\n[ \n]*")


def local(el: etree._Element) -> str:
    return el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""


def render(root: etree._Element, *, blocks: frozenset[str], skip: frozenset[str], images: str | None = None) -> str:
    out: list[str] = []

    def walk(el: etree._Element) -> None:
        name = local(el)
        if name and name not in skip:
            block = name in blocks
            if block:
                out.append("\n")
            if name in ("img", "GPH") and images:
                out.append(images)
            # Line breaks inside the file's own text are layout, not structure.
            if el.text:
                out.append(el.text.replace("\n", " "))
            for child in el:
                walk(child)
                if child.tail:
                    out.append(child.tail.replace("\n", " "))
            if name.lower() in ("td", "th"):
                out.append(" | ")
            elif name == "br":
                out.append("\n")
            if block:
                out.append("\n")

    walk(root)
    text = _NEWLINES.sub("\n", _SPACE.sub(" ", "".join(out))).strip()
    text = re.sub(r"(?: \|)+ ?$", "", text, flags=re.M)
    # "(a)" alone on a line belongs with the words that follow it.
    return re.sub(r"^((?:\(\w{1,5}\) ?)+)\n(?=.)", lambda m: m[1].rstrip() + " ", text, flags=re.M)


def one_line(el: etree._Element | None, skip: frozenset[str] = frozenset()) -> str:
    return "" if el is None else " ".join(render(el, blocks=frozenset(), skip=skip).split())
