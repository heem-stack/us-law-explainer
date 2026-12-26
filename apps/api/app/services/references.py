"""Finds the other laws that a law's own words mention, for "This law mentions".

"Section 12-551 applies" is no help to a reader who cannot open section 12-551.
The links are read from the text each time a law is shown, so nothing is stored
and nothing goes stale. A mention becomes a link only when we hold exactly that
law; one that could mean several laws ("section 5 of that Act") is left alone."""

import re

from app.services.state_citations import all_state_citations

MOST = 30  # links on one page

_NUMBER = r"\d+[A-Za-z]{0,3}(?:[.:-]\d+[A-Za-z]{0,3}|-[A-Za-z]\b)*(?:,\d{3}\b)?"
_NUMBERED = rf"{_NUMBER}(?:\s?\([\w.]{{1,5}}\))*"
_SECTIONS = re.compile(
    rf"(?:§+|\bsections?|\bsecs?\.|\bss?\.)\s*({_NUMBERED}(?:\s*(?:,\s*(?:and|or)|,|and/or|and|or|to|through)\s+(?:§+\s*|ss?\.\s*)?{_NUMBERED})*)",
    re.I)
_UNITED_STATES = re.compile(
    rf"\b(\d{{1,2}})\s+(U\.?\s?S\.?\s?C\.?|C\.?\s?F\.?\s?R\.?)(?:\s?A\.)?\s*(?:§+|secs?\.|sections?|s\.)?\s*({_NUMBER})", re.I)

_AND_SECTION = re.compile(r"\s*(?:,|,?\s(?:or|and))\s+(?=section|§)")

# What follows a number says whose it is: "of this title", "of the Penal Code", "of the Clean Air Act".
_WHOSE = re.compile(r"\)?(?:,?\s+(?:of|in)\s+(?:the\s+)?|,\s+(?=(?:[A-Z][\w']*,?\s+(?:and\s+|&\s+)?){1,4}Code\b))(.{1,160})", re.S)
_PART_OF = re.compile(r"(?:(?:sub)?(?:chapter|title|part|article|division)\s+\w[\w.-]*,?\s+of\s+(?:the\s+)?)+(?=this\b|[A-Z])", re.I)
_OWN_CODE = re.compile(
    r"this (?:title|chapter|code|part|subpart|article|subchapter|subtitle|division)\b|"
    r"(?:[A-Z]\w+\s+){0,3}(?:Revised|General|Compiled|Codified|Annotated)\s+(?:Code|Statutes|Laws)\b|"
    r"(?!United|Internal)[A-Z]\w+(?:\s[A-Z]\w+)?\s+Statutes\b|(?:Idaho|Utah|Indiana|Iowa) Code\b", re.I)
_TITLE = re.compile(r"(?:title|chapter)\s+(\d+\w*)", re.I)
_NAMED_CODE = re.compile(r"((?:[A-Z][\w']*,?\s+(?:and\s+|&\s+)?){1,4})(?:Code|Law)\b", re.I)
_CODE_OF_CIVIL_PROCEDURE = re.compile(r"Code of (Civil|Criminal) Procedure", re.I)
# California, Texas and New York have many codes, each with its own numbers.
_MANY_CODES = re.compile(r"(Cal\.|Tex\.|N\.Y\.) (.+?)( Code| Law)?(?= §)")
_SHORT = {
    "agriculture": "agric.", "alcoholic beverage": "alco. bev.", "banking": "banking", "business and commerce": "bus. & com.",
    "business and professions": "bus. & prof.", "civil": "civ.", "commercial": "com.", "corporations": "corp.",
    "criminal procedure": "crim. proc.", "domestic relations": "dom. rel.", "education": "educ.", "election": "elec.",
    "elections": "elec.", "environmental conservation": "envtl. conserv.", "estates": "est.", "evidence": "evid.",
    "executive": "exec.", "family": "fam.", "finance": "fin.", "financial": "fin.", "fish and game": "fish & game",
    "general business": "gen. bus.", "general municipal": "gen. mun.", "general obligations": "gen. oblig.",
    "government": "gov't", "harbors and navigation": "harb. & nav.", "health and safety": "health & safety",
    "human resources": "hum. res.", "insurance": "ins.", "judiciary": "jud.", "labor": "lab.",
    "local government": "loc. gov't", "mental hygiene": "mental hyg.", "natural resources": "nat. res.",
    "occupations": "occ.", "parks and wildlife": "parks & wild.", "penal": "penal", "probate": "prob.", "property": "prop.",
    "public health": "pub. health", "public resources": "pub. res.", "public utilities": "pub. util.",
    "real property": "real prop.", "revenue and taxation": "rev. & tax.", "social services": "soc. serv.",
    "streets and highways": "sts. & high.", "tax": "tax", "transportation": "transp.", "utilities": "util.",
    "vehicle": "veh.", "vehicle and traffic": "veh. & traf.", "water": "water", "welfare and institutions": "welf. & inst.",
}

# "Ariz. Rev. Stat. § " and "12-542"; "K.S.A. " and "26-501"; "735 ILCS 5/" and "13-202"
_OWN_NUMBER = re.compile(r"(.*(?:§ |/)|.* )(.+)$")
_ILLINOIS = re.compile(r"\b(\d+) ILCS (\d+/\d[\w.-]*\w)")
_NEW_JERSEY = re.compile(r"\bC\.\s?(\d+\w*:\d\w*-\d[\w.]*\w|\d+\w*:\d\w*-\d)")
_ALASKA = re.compile(r"\bAS (\d\d\.\d\d\.\d{3})\b")
_MONTANA = re.compile(r"(?<![\w-])(\d{1,2}-\d{1,2}-\d{3,4})\b(?!-)")  # its code gives the number alone
_BY_NUMBER = [(_ILLINOIS, "{} ilcs {}", " ILCS "), (_NEW_JERSEY, "n.j. stat. § {}", "N.J."), (_ALASKA, "alaska stat. § {}", "Alaska"),
              (_MONTANA, "mont. code ann. § {}", "Mont.")]
_RANGE = re.compile(r"(\d+|\d+\w*\.\d+\w*)-(\d+|\d+\w*\.\d+\w*)$")

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
         "nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_COUNT = "|".join(sorted((*_ONES[1:], *_TENS, "hundred", "thousand"), key=len, reverse=True))
_SPELLED = re.compile(rf"(?<=\b[Ss]ection )(?:{_COUNT})(?:[\s-]+(?:and )?(?:{_COUNT}))*(?:-([a-z])|\s([A-Z]))?\b(?![\s-](?:{_COUNT}))")


def _digits(spelled: re.Match) -> str:
    """New York and Massachusetts write "section four hundred sixty-one"."""
    total = current = 0
    for word in re.findall(rf"\b(?:{_COUNT})\b", spelled[0].lower()):
        if word == "thousand":
            total, current = (current or 1) * 1000, 0
        elif word == "hundred":
            current = (current or 1) * 100
        else:
            current += _ONES.index(word) if word in _ONES else (_TENS.index(word) + 2) * 10
    return f"{total + current}" + (f"-{spelled[1]}" if spelled[1] else spelled[2] or "")


def _renumbered(citation: str, number: str, title: str | None) -> str | None:
    """`citation` with another section's number, and another title's where one is named."""
    before, own = _OWN_NUMBER.match(citation).groups()
    if title:
        # "42 U.S.C. § ", "Mass. Gen. Laws ch. 90, § ", "Del. Code tit. 11, § "
        before, changed = re.subn(r"^\d+\w*(?= )|(?<=\bch\. )[\w-]+|(?<=\btit\. )[\w-]+", title, before, count=1)
        return before + number if changed else None
    if citation.startswith("Ind. Code") and "-" not in number:  # "section 18 of this chapter" is the end of the number
        return before + own[:own.rfind("-") + 1] + number
    # In a code whose numbers all name their chapter, a number that does not is some act's.
    marks = [m for m in "-:." if m in own]
    if marks and not any(m in number for m in marks) and not _MANY_CODES.match(citation):
        return None
    return before + number


def _first(number: str, citation: str) -> str:
    """The start of "627.730-627.7405". In a code whose own numbers have dashes, "12-551" is one number."""
    found = _RANGE.match(number)
    if found and ("." in found[1] and "." in found[2] or re.search(r"u\.s\.c|c\.f\.r", citation, re.I)):
        return found[1]
    return number


def _whose(citation: str, after: str) -> tuple[str, str | None] | None:
    """The citation to copy, and the title to put in it. None when the number is not ours to follow."""
    # The U.S. Code says "of this title"; a bare number is an act's own, except in title 18.
    federal = " U.S.C. " in citation and not citation.startswith("18 ")
    if re.match(r"\s*\(\d+ ILCS", after):  # the full citation follows
        return None
    found = _WHOSE.match(after)
    if not found:
        return None if federal else (citation, None)
    said = found[1]
    title = _TITLE.match(said)
    if part := _PART_OF.match(said):
        said = said[part.end():]
    if many := _MANY_CODES.match(citation):
        if _OWN_CODE.match(said) and said.lower().startswith("this"):
            return citation, None
        named = _CODE_OF_CIVIL_PROCEDURE.match(said) or _NAMED_CODE.match(said)
        if not named:
            return None
        name = re.sub(r",?\s+(?:&|and)\s+", " and ", named[1].strip().lower())
        if named.re is _CODE_OF_CIVIL_PROCEDURE:
            short = f"{name[:4]}. proc."
        elif name not in _SHORT:
            return None
        else:
            short = _SHORT[name]
        return f"{many[1]} {short}{many[3] or ' Code'}{citation[many.end():]}", None
    if " ILCS " in citation and said.lower().startswith("this act"):  # there, an act is what has its own numbers
        return citation, None
    if _OWN_CODE.match(said) and not (federal and not said.lower().startswith("this")):
        return citation, title[1] if title else None
    return (citation, title[1]) if title and not _NAMED_CODE.match(said) else None


def mentioned(text: str, citation: str) -> list[str]:
    """Citations as we write them, in lowercase and in the order the law mentions them."""
    text = re.sub(r"\[[^\]]*\]", lambda m: " " * len(m[0]), text)  # the history of the law, "[2017 c.324 §1]"
    text = _SPELLED.sub(_digits, text)
    found = all_state_citations(text)
    for m in _UNITED_STATES.finditer(text):
        name = "u.s.c." if "s" in m[2].lower() else "c.f.r."
        found.append((m.start(), f"{m[1]} {name} § {_first(m[3], name).lower()}"))
    for pattern, form, where in _BY_NUMBER:
        if where in citation:
            found += [(m.start(), form.format(*(part.lower() for part in m.groups()))) for m in pattern.finditer(text)]
    for m in _SECTIONS.finditer(text):
        if re.search(r"(?:U\.?S\.?C\.?|C\.?F\.?R\.?|\bAct,?|\bStat\.|\bR\.S\.?|\b[A-Z]{3})\s*$", text[max(0, m.start() - 12):m.start()]):
            continue  # already read above, or an act's own number
        end = m.end()  # in "section 5 or section 6 of the Penal Code", the last words are about both
        while (on := _AND_SECTION.match(text, end)) and (next_one := _SECTIONS.match(text, on.end())):
            end = next_one.end()
        if not (whose := _whose(citation, text[end:end + 180])):
            continue
        for number in re.finditer(_NUMBER, re.sub(r"\([^)]*\)", lambda b: " " * len(b[0]), m[1])):
            if other := _renumbered(whose[0], _first(number[0], citation), whose[1]):
                found.append((m.start() + number.start(), other.lower()))
    ordered = dict.fromkeys(name for _, name in sorted(found))
    ordered.pop(citation.lower().split("*")[0], None)  # New York marks a second text of a section with "*2"
    return list(ordered)[:MOST]
