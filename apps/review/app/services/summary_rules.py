"""What the rewrite of one part of a law must keep, checked without a model.

A model that checks a rewrite misses some mistakes, and these rules catch several
of the ones that change a law the most: a limit without its direction, a dropped
exception, "on purpose" left out, a penalty the law does not have. They look at
words, not meaning, so passing them does not prove a rewrite right."""

import re

from app.services import summary_check
from app.services.summary_check import compare

# (pattern in the law, pattern the rewrite must then have, what to tell the writer)
_KEEP = [
    (r"\b(?:not|nor|no)\s+(?:be\s+)?(?:more|greater|later|longer)\s+than|\bnot\s+(?:to\s+)?exceed|"
     r"\b(?:may|shall|must)\s+not\s+exceed|\bmaximum\b|\bup to\b|\bor less\b|\bor fewer\b|\bwithin\b|"
     r"\bat most\b",
     r"\bup to\b|\bat most\b|\bmore than\b|\bno later\b|\bmaximum\b|\bmost\b|\bor less\b|\bor fewer\b|"
     r"\bwithin\b|\blimit|\bbefore\b|\bhighest\b|\bover\b|\bno longer than\b|"
     r"\bin the \w+ (?:day|year|month)s?\b|\binside\b|\bby the\b|\bexceed|\bin under\b|"
     r"\b(?:day|year|month|hour|week)s (?:after|from|of)\b|\bin or on\b|"
     r"\binto?\b.*\b(?:home|building|house)|\bin\b",
     'the law sets an upper limit ("not more than", "up to", "within") that the rewrite does not show'),
    (r"\bat least\b|\bnot\s+(?:less|fewer|sooner|earlier)\s+than|\bno\s+(?:less|fewer)\s+than|\bminimum\b|"
     r"\bor (?:older|more|greater|longer)\b",
     r"\bat least\b|\bless than\b|\bfewer than\b|\bminimum\b|"
     r"\bor (?:older|more|greater|longer|higher|over)\b|\blowest\b|\bnot? (?:sooner|earlier)\b",
     'the law sets a lower limit ("at least", "not less than") that the rewrite does not show'),
    (r"\bunless\b|\bexcept\b|\bexcluding\b|\bother than\b|\bexception",
     r"\bunless\b|\bexcept|\bother than\b|\bbut\b|\bdo(?:es)? not (?:apply|count|include)|\bonly\b|\bnot\b|"
     r"\bexclud|\bif\b",
     'the law has an exception ("unless", "except") that the rewrite does not show'),
    (r"\b(?:except|unless|if not)\b[^.;]{0,20}\botherwise\b",
     r"\botherwise\b|\bunless\b|\bexcept|\bdifferent|\b(?:other|another) (?:law|section|rule|part)|\banything else\b",
     'the law says "except as otherwise provided" (another law or paper can set a different rule), and the rewrite does not'),
    (r"\bonly (?:if|when|to|for|after|in|as|by)\b|\bsolely\b|\bexclusively\b",
     r"\bonly\b|\bunless\b|\bsolely\b|\bjust\b|\bmust\b|\bcannot\b|\bno other\b",
     'the law limits this ("only") and the rewrite does not'),
    (r"\b(?:may|shall|must|does|do|is|are|can|will)\s+not\b|"
     r"\bno (?:person|landlord|tenant|court|agency|state|employer|action)\b|\bunlawful\b|\bprohibited\b|"
     r"\bcannot\b|\bnot be\b",
     r"\bnot\b|n['’]t\b|\bcannot\b|\bno\b|\bnever\b|\billegal\b|\bagainst the law\b|\bunless\b|\bwithout\b|"
     r"\bnobody\b|\bneither\b|\bnor\b|\bcrime\b|\bunlawful\b|\bbans?\b|\bonly\b|\bkeeps?\b|\bfree from\b|"
     r"\blose|\beven if\b|\bregardless\b|\bno matter\b",
     'the law says something is not allowed or does not apply, and the rewrite has no "not"'),
    (r"\bpresum(?:ed|ption|ptively|es)\b|\bprima facie\b",
     r"\bpresum|\bassum|\btreat|\bunless\b|\bcounts? as\b|\btaken (?:as|to)\b|\bconsidered\b|"
     r"\bprove[ns]?\b|\bproof\b|\bevidence\b|\bbelieve",
     'the law only presumes this (it can be shown otherwise)'),
    (r"\breasonabl[ye]\b|\bunreasonabl[ye]\b",
     r"reason|\bfair\b|\bsensible\b",
     'the word "reasonable" is missing'),
    (r"\bknowing(?:ly)?\b|\bknows\b|\bwith knowledge\b|\bactual knowledge\b",
     r"\bkn(?:ow|ew|own)|\baware\b",
     'the law requires knowing, and the rewrite does not say so'),
    (r"\bwil?lful(?:ly)?\b",
     r"\bwil?lful|\bon purpose\b|\bintention|\bintend|\bdeliberate|\bmean to\b|\bknow",
     'the law requires "willfully", and the rewrite does not say so'),
    (r"\bintent(?:ional(?:ly)?)?\b|\bintend(?:s|ed|ing)?\b|\bpurposely\b",
     r"\bintent|\bintend|\bon purpose\b|\bplan(?:s|ned|ning)?\b|\bmean(?:s|t|ing)? to\b|"
     r"\bwant(?:s|ed|ing)?\b|\bdeliberate|\btrying to\b|\bpurpose\b|\bgoal\b|\bhop(?:es|ing)\b",
     'the law requires intent, and the rewrite does not say so'),
    (r"\breckless(?:ly)?\b",
     r"\breckless|\bignor|\bcareless|\bdisregard|\brisk",
     '"recklessly" is missing'),
    (r"\bnegligen(?:t|ce|tly)\b",
     r"\bnegligen|\bcareless|\bcareful|\bcare\b",
     '"negligence" is missing'),
    (r"\bmaterial(?:ly)\b|\bmaterial (?:fact|misrep|breach|noncompl|non-compl|omission|change|provision)",
     r"\bmaterial|\bimportant\b|\bmatters?\b|\bserious|\bsignificant|\bmajor|\bbig\b",
     '"material" (it has to matter) is missing'),
    (r"\bsubstantial(?:ly)?\b",
     r"\bsubstantial|\blarge|\bbig\b|\bserious|\bsignificant|\bmajor|\bmuch\b|\bmostly\b|\bmost\b|"
     r"\bnearly\b|\balmost\b|\bstrong\b|\breal\b|\bgreat|\bconsiderable\b|\bimportant\b|\bbasic|"
     r"\bin large part\b|\bclose",
     '"substantial" is missing'),
    (r"\bwritten\b|\bin writing\b",
     r"\bwrit(?:ten|ing|e)\b|\bletter\b",
     '"written" is missing'),
    (r"\bgood[- ]faith\b|\bbona fide\b",
     r"\bgood[- ]faith\b|\bhonest|\bgenuine|\bbona fide\b|\breal\b|\bsincere",
     '"good faith" is missing'),
    (r"\bcertified mail\b",
     r"\bcertified\b",
     '"certified mail" is missing'),
    (r"\bcourt\b|\bjudge\b",
     r"\bcourt|\bjudge|\bsu(?:e|ed|ing)\b|\blawsuit|\btribunal|\bcase\b",
     'the court is not mentioned'),
    (r"\bconsent(?:s|ed)?\b",
     r"\bconsent|\bagree|\bpermission|\bapprov|\ballow|\bsay(?:s)? yes",
     'consent is not mentioned'),
    (r"\bemergenc(?:y|ies)\b",
     r"\bemergenc",
     'the emergency rule is missing'),
    (r"\blocked\b",
     r"\block",
     '"locked" is missing'),
    (r"\bnight(?:time)?\b",
     r"\bnight",
     '"at night" is missing'),
    (r"\bin addition to\b",
     r"\bin addition\b|\bon top of\b|\bbesides\b|\bas well as\b|\balso\b|\bplus\b|\banother\b|"
     r"\bother than\b|\bbeyond\b|\bextra\b|\bmore than just\b|\badded to\b|\band\b",
     '"in addition to" is missing'),
    (r"\bor both\b",
     r"\bboth\b|\bor\b",
     'the punishment can be one, the other, "or both", and the rewrite does not say so'),
    (r"\b(?:or )?about\b(?= (?:what|the) time)|\bapproximate(?:ly)?\b",
     r"\babout\b|\bapproximate|\baround\b|\broughly\b|\bestimate|\bclose to\b|\bnear",
     '"approximate" is missing, so the rewrite is stricter than the law'),
    (r"\bvisible\b",
     r"\bvisible|\bsee(?:n|s)?\b|\bin (?:plain )?(?:sight|view)\b|\bshow(?:s|n|ing)?\b",
     '"visible" is missing'),
    (r"\b(?:null and )?void\b|\bunenforceable\b",
     r"\bvoid|\binvalid|\bno (?:legal )?(?:effect|force)\b|\bnot (?:valid|legal|binding|count|enforce)|\benforce|\bcancel|"
     r"\bdoes(?: not|n't) count\b|\bnot have (?:any )?(?:legal )?(?:effect|force)|\bends?\b|\bworthless",
     '"void" means it has no legal effect, and the rewrite does not say that'),
    (r"\bconvicted\b|\b(?:up)?on conviction\b",
     r"\bconvict|\bfound guilty\b|\bguilty\b|\bpunish|\bpenalt|\bcrime",
     'the law requires a conviction, and the rewrite does not say so'),
    (r"\bunlawful(?:ly)? (?:enter|entr|remain|entered)",
     r"\bunlawful|\billegal|\bagainst the law\b|\bno (?:legal )?right\b|\bbreak(?:s|ing)? the law",
     'the law says "unlawfully", which is more than "without permission"'),
    (r"\bconspicuous(?:ly)?\b",
     r"\bconspicuous|\beasy to (?:see|notice|spot)|\bnotice|\bstand(?:s)? out|\bclear|\bvisible|\bseen?\b",
     '"conspicuous" (easy to notice) is missing'),
    (r"\bimpractica(?:ble|l)\b|\bimpossible\b",
     r"\bimpractica|\bimpossible|\bnot (?:possible|practical)|\bcannot\b|\bcan't\b",
     'the "impracticable" exception is missing'),
    (r"\bat (?:the same|a|the) rate\b",
     r"\brates?\b|\bper (?:day|week|month|year|cent)\b|\b(?:each|every) (?:day|week|month|year)\b|\bpercent|%",
     'the law says "at the same rate" or "at the rate of": the amount grows with time, and the rewrite gives it as one sum'),
    (r"\bwithout (?:any )?(?:abatement|reduction|deduction|offset|set-?off)\b",
     r"\b(?:in|the) full\b|\bfully\b|\bwithout\b|\bwhole\b|\bentire\b",
     '"without abatement or reduction" means in full, with nothing taken off'),
    (r"\bexcept to the extent\b",
     r"\bexcept|\bunless\b|\bother than\b|\bto the extent\b|\bstill\b|\bcan (?:only )?(?:get|recover|collect)\b",
     'the law takes something back with "except to the extent": say what is still allowed'),
    (r"\bin the (?:best )?interests? of\b",
     r"\binterests?\b|\bgood for\b|\bbest for\b|\bbenefit|\bbehalf\b|\bon the side of\b",
     'keep "in the interests of", apart from any other purpose the law lists'),
]

# Words of consequence that must come from the law: (name, pattern in the rewrite, pattern in the law)
_MUST_COME_FROM_THE_LAW = [
    ('jail or prison', r"\bjail|\bprison", r"\bimprison|\bjail|\bprison|\bconfine|\bincarcerat|\bcustody|\bcorrection|\bdetention|\bpenitentiary"),
    ('a fine', r"\bfine[ds]?\b", r"\bfine[ds]?\b|\bpenalt|\bforfeit|\$|\bdollars"),
    ('a crime', r"\bcrime|\bfelony|\bmisdemeanor|\bcriminal", r"\bcrim|\bfelon|\bmisdemeanor|\boffen[sc]e|\bguilty|\bimprison|\bburglary|\btheft|\bassault|"
     r"\bunlawful|\brobbery"),
    ('"reasonable"', r"\breasonabl", r"\breasonabl"),
    ('police', r"\bpolice\b", r"\bpolice|\bofficer|\blaw enforcement|\bsheriff|\bpatrol"),
]

# Crimes and wrongs with a legal meaning of their own: "arson" is not "starting a fire".
_NAMED = {
    "arson": r"\barson", "burglary": r"\bburglar", "robbery": r"\brobber", "aggravated robbery": r"\baggravated robber",
    "larceny": r"\blarceny|\btheft|\bsteal|\bstole", "theft": r"\btheft|\bthief|\bsteal|\bstole",
    "kidnapping": r"\bkidnap", "manslaughter": r"\bmanslaughter", "murder": r"\bmurder", "rodents": r"\brodent|\brats?\b|\bmice\b",
    "adultery": r"\badulter", "perjury": r"\bperjur|\bl(?:ie|ied|ying) under oath",
}

# "a different part of the law applies" leaves the reader with nowhere to look.
_POINTER = re.compile(r"(?:§+|\b(?:sections?|chapters?|articles?|titles?|ORS|RCW|s\.|ss\.))\s*\(?\d[\w.:-]*", re.I)
_VAGUE_POINTER = (r"\b(?:a different|another|a separate|an other) (?:part|section) of (?:the|this) law\b|"
                  r"\b(?:specific|certain|some) (?:other )?(?:laws|sections)\b|\blaws? listed\b|\bspecific law\b")

# Which side of a limit the limit itself is on. "Not more than 30" allows 30; "less than 30" does not.
_AMOUNT = r"(?:the |a |an |\$)?(?P<n>\d[\d,]*(?:\.\d+)?|(?:%s)(?:[\s-]+(?:%s))*)\b"
_ALLOWS = (r"(?:not|no|nor)\s+(?:be\s+)?(?:more|greater|later|longer)\s+than|(?:does|do|may|shall|must|to|can)?\s*not\s+(?:to\s+)?exceed|"
           r"cannot exceed|up to|at most")
_STOPS_SHORT = r"(?<!not )(?<!no )(?<!nor )(?:less|fewer) than|(?<!not )(?<!no )under"
_AT_LEAST = r"at least|(?:not|no)\s+(?:less|fewer)\s+than"
_ABOVE = r"(?<!not )(?<!no )(?<!nor )(?:more|greater|longer) than|(?<!not )exceed(?:s|ing)?|(?<!not )(?<!no )over"

_REMARK = (
    r"\bnot (?:provided|given|included|shown|available|listed) (?:here|in this|in the text)|"
    r"\bcannot see\b|\bin the text provided\b|\bthe text (?:is|does)\b|\bas an ai\b|\bhere is\b|"
    r"\bthis part of the law\b|\bthe rewrite\b")

# Numbers that are an outline or a pointer to another law, not an amount.
_NOT_AMOUNTS = [
    r"(?:(?<=[.;:])|(?<=[.;:]\s))\d{1,2}\.(?=[A-Z])",  # "if it is: 1.Already covered ... 2.A motorboat"
    r"(?m)^\s*\d{1,2}\.(?=\s)",
    r"\b\d+[A-Za-z]?(?:[.-]\d+[A-Za-z]?)*\.\d{3,}\b|\b\d{1,3}-\d+(?:[.-]\d+)*\b",
    r"\b(?:s|ss|secs?|§+|ORS|RCW|IC)\.?\s*\d[\w.:-]*(?:\s*(?:,|or|and|to)\s*\d[\w.:-]*)*",
    r"\[[^\]]*\]|\bc\.\s?\d+|§+\s*\d+",
    r"(?i)\b(?:one or two|either|both|the|these|those|two) (?:two )?"
    r"(?:things|ways|rules|reasons|cases|kinds|types|conditions|times when)\b",
]


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.I) is not None


def _amounts_only(text: str) -> str:
    for pattern in _NOT_AMOUNTS:
        text = re.sub(pattern, " ", text)
    return text


# "marked 'Dangerous. Keep Away'": what must be written, however short it is.
_MUST_BE_WRITTEN = re.compile(
    r"\b(?:mark(?:ed|ing)?|label(?:l?ed)?|stamped|read(?:s|ing)?|sign|legend|statement|notice)\b[^.;“\"]{0,40}"
    r"(?:“([^”]+)”|\"([^\"]+)\")", re.I)


def _quotations(law: str) -> list[str]:
    law = re.sub(r"''|``", '"', law)
    required = [(a or b).rstrip(",.;") for a, b in _MUST_BE_WRITTEN.findall(law)]
    curly = re.findall(r"“([^”]{12,}?)[,.;]?”", law)
    straight = [q.rstrip(",.;") for q in law.split('"')[1::2] if len(q) >= 12]
    long = [q for q in curly + straight if len(q.split()) >= 4]
    return list(dict.fromkeys(required + long))


def _words(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text).lower().strip()


def _limits(kind: str, text: str) -> set[float]:
    words = "|".join(sorted((*summary_check.VALUES, *summary_check.SCALES), key=len, reverse=True))
    found = re.finditer(rf"(?:{kind})\s+{_AMOUNT % (words, words)}", text, re.I)
    return {n for m in found for n in summary_check.numbers(m["n"] if m["n"].lower() != "one" else "1")}


def _moved_limits(law: str, rewrite: str) -> list[str]:
    """Limits whose own number changed sides, such as "not more than 30" told as "less than 30"."""
    found = []
    for in_law, in_rewrite, message in (
        (_ALLOWS, _STOPS_SHORT, 'the law allows exactly {n} ("not more than"), so "less than {n}" is wrong; write "up to {n}"'),
        (_STOPS_SHORT, _ALLOWS, 'the law says "less than {n}", so "up to {n}" is wrong'),
        (_AT_LEAST, _ABOVE, 'the law counts exactly {n} ("at least"), so "more than {n}" is wrong; write "at least {n}"'),
        (_ABOVE, _AT_LEAST, 'the law says "more than {n}", so "at least {n}" is wrong'),
    ):
        moved = (_limits(in_law, law) & _limits(in_rewrite, rewrite)) - _limits(in_rewrite, law)
        found += [message.format(n=f"{n:,.10g}") for n in sorted(moved)]
    return found


def problems(law: str, rewrite: str) -> list[str]:
    """What is wrong, in sentences the writer can act on. Empty when nothing was found."""
    found = []
    # "within the building" is a place, not a limit.
    limits = re.sub(r"\bwithin (?:the|a|an|this|that|such|its|his|their|any)\b", "in the", law, flags=re.I)
    limits = re.sub(r"\bto the maximum extent\b", "", limits, flags=re.I)
    for in_law, in_rewrite, message in _KEEP:
        if _has(in_law, limits) and not _has(in_rewrite, rewrite):
            found.append(message)

    added, left_out = compare(_amounts_only(rewrite), _amounts_only(law))
    if added:
        found.append("numbers that are not in the law: " + ", ".join(added))
    if left_out:
        found.append("numbers left out: " + ", ".join(left_out))

    found += _moved_limits(law, rewrite)

    for name, in_rewrite in _NAMED.items():
        if _has(rf"\b{name}\b", law) and not _has(in_rewrite, rewrite):
            found.append(f'"{name}" has its own meaning in law and must be named')
    if _has(_VAGUE_POINTER, rewrite) and (named := _POINTER.search(law)):
        found.append(f'name the law it points to ("{named[0]}"), so that a reader can look it up')

    for quotation in _quotations(law):
        if _words(quotation) not in _words(rewrite):
            found.append(f'words the law puts in quotation marks must stay exactly the same: "{quotation}"')

    if _has(r"\bshould\b", rewrite) and not _has(r"\bshould\b", law):
        found.append('"should" makes a duty sound like advice; the law does not say "should"')
    if _has(r"\ball of (?:these|the following)\b|\bboth of these\b", rewrite) and not _has(r"\band\b|\ball\b|\bboth\b", law):
        found.append('"all of these" is wrong: the law does not join the list with "and"')
    if (_has(r"\ball of (?:these|the following)\b", rewrite) and "\n" in law
            and not _has(r"(?m)\band\s*$|\ball\b|\beach\b|\bboth\b", law)):
        found.append("the law does not say that all the listed items are needed")
    if _has(r"\bany of (?:these|the following)\b", rewrite) and not _has(r"\bor\b|\bany\b|\beither\b|\bone\b", law):
        found.append("the law does not say that any one of the listed items is enough")

    if re.match(r"\s*- ", rewrite):
        found.append("the list has no opening words: first say who must, may or cannot do what is listed")
    if _has(r"\bvotes? (?:up)?on\b", law) and _has(r"\bvotes? to (?:adopt|approve|pass)\b", rewrite) and not _has(r"\bvotes? to\b", law):
        found.append('the law has them vote on it, and they can vote no; write "vote on whether to"')
    if _has(r"\b(?:any|one) of (?:such|these|those) purposes\b|\b(?:any )?such purposes?\b", law) and _has(r"\bany purpose\b", rewrite):
        found.append('"any purpose" is wider than the law, which means only the purposes it lists')

    if _has(_REMARK, rewrite):
        found.append("a stray remark about the text itself")
    for name, in_rewrite, in_law in _MUST_COME_FROM_THE_LAW:
        if _has(in_rewrite, rewrite) and not _has(in_law, law):
            found.append(f"{name} is not in the law")
    return found
