"""What the rewrite of one part of a law must keep, checked without a model.

A model that checks a rewrite misses some mistakes, and these rules catch several
of the ones that change a law the most: a limit without its direction, a dropped
exception, "on purpose" left out, a penalty the law does not have. They look at
words, not meaning, so passing them does not prove a rewrite right."""

import re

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
    (r"\bimpractica(?:ble|l)\b|\bimpossible\b",
     r"\bimpractica|\bimpossible|\bnot (?:possible|practical)|\bcannot\b|\bcan't\b",
     'the "impracticable" exception is missing'),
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

_REMARK = (
    r"\bnot (?:provided|given|included|shown|available|listed) (?:here|in this|in the text)|"
    r"\bcannot see\b|\bin the text provided\b|\bthe text (?:is|does)\b|\bas an ai\b|\bhere is\b|"
    r"\bthis part of the law\b|\bthe rewrite\b")

# Numbers that are an outline or a pointer to another law, not an amount.
_NOT_AMOUNTS = [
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

    if _has(_REMARK, rewrite):
        found.append("a stray remark about the text itself")
    for name, in_rewrite, in_law in _MUST_COME_FROM_THE_LAW:
        if _has(in_rewrite, rewrite) and not _has(in_law, law):
            found.append(f"{name} is not in the law")
    return found
