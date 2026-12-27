"""Reads the short names lawyers and court papers use for a state's code.

We cite Washington's code as "Wash. Rev. Code § 9A.32.030", but tickets,
notices and court forms there say "RCW 9A.32.030". Only names that belong to
one state are here: "R.C." and "I.C." could be several."""

import re

_NUMBER = r"\s*(?:§+|sections?|sec\.?|ann\.?|\s)*\s*(\d\w*(?:[.:-]\w+|,\d{1,3}[a-z]?\b)+)"  # "58-25,108" is one number


def _letters(name: str) -> str:
    """RCW, R.C.W. and R. C. W. are the same name."""
    return r"(?<![\w.])" + r"\.?\s?".join(name) + r"\b\.?"


# The numbers of all of these have a dot, colon or dash in them, and `_NUMBER`
# insists on one, so "40 hrs 2 days" is not a law of Hawaii.
_BY_SECTION = {
    "ACA": ("Arkansas", "ark. code ann. § {}"),
    "ARS": ("Arizona", "ariz. rev. stat. § {}"),
    "CRS": ("Colorado", "colo. rev. stat. § {}"),
    "CGS": ("Connecticut", "conn. gen. stat. § {}"),
    "FS": ("Florida", "fla. stat. § {}"),
    "OCGA": ("Georgia", "o.c.g.a. § {}"),
    "HRS": ("Hawaii", "haw. rev. stat. § {}"),
    "KSA": ("Kansas", "k.s.a. {}"),
    "KRS": ("Kentucky", "krs {}"),
    "MCLA": ("Michigan", "mich. comp. laws § {}"),
    "MCL": ("Michigan", "mich. comp. laws § {}"),
    "MCA": ("Montana", "mont. code ann. § {}"),
    "NCGS": ("North Carolina", "n.c. gen. stat. § {}"),
    "NDCC": ("North Dakota", "n.d. cent. code § {}"),
    "NRS": ("Nevada", "nev. rev. stat. § {}"),
    "NJSA": ("New Jersey", "n.j. stat. § {}"),
    "NJS": ("New Jersey", "n.j. stat. § {}"),
    "NMSA": ("New Mexico", "n.m. stat. ann. § {}"),
    "ORC": ("Ohio", "ohio rev. code § {}"),
    "ORS": ("Oregon", "or. rev. stat. § {}"),
    "RIGL": ("Rhode Island", "r.i. gen. laws § {}"),
    "RSA": ("New Hampshire", "n.h. rev. stat. § {}"),
    "SDCL": ("South Dakota", "s.d. codified laws § {}"),
    "TCA": ("Tennessee", "tenn. code ann. § {}"),
    "UCA": ("Utah", "utah code § {}"),
    "RCW": ("Washington", "wash. rev. code § {}"),
    "RSMo": ("Missouri", "mo. rev. stat. § {}"),
}
_PATTERNS = [
    (re.compile(_letters(name) + _NUMBER, re.I), state, form) for name, (state, form) in _BY_SECTION.items()
] + [
    (re.compile(pattern, re.I), state, form)
    for pattern, state, form in (
        (r"(\d+\.\d+)\s*,?\s*r\.?s\.?mo\b", "Missouri", "mo. rev. stat. § {}"),
        (r"(?<![\w.])(?:m\.?\s?)?g\.?\s?l\.?\s*(?:c|ch|chap|chapter)?\.?\s*(\d+\w*)\s*,?\s*(?:§+|s\.|sections?|sec\.?)\s*(\d[\w-]*)",
         "Massachusetts", "mass. gen. laws ch. {}, § {}"),
        (r"\b(\d+\w?)\s*v\.?\s?s\.?\s?a\.?\s*(?:§+|sections?|sec\.?)?\s*(\d\w*)", "Vermont", "vt. stat. ann. tit. {}, § {}"),
        (r"\b(\d+-?\w?)\s*m\.?\s?r\.?\s?s\.?(?:\s?a\.?)?\s*(?:§+|sections?|sec\.?)?\s*(\d[\w-]*)", "Maine", "me. rev. stat. tit. {}, § {}"),
        (r"\b(\d+\w?)\s*o\.?\s?s\.?\s*(?:§+|sections?|sec\.?)\s*(\d[\w.-]*)", "Oklahoma", "okla. stat. tit. {}, § {}"),
        (r"\b(\d+)\s*pa\.?\s?c\.?\s?s\.?(?:\s?a\.?)?\s*(?:§+|sections?|sec\.?)?\s*(\d[\w.]*)", "Pennsylvania", "{} pa. c.s. § {}"),
        (r"\b(\d+)\s*del\.?\s*c\.?(?:ode)?\s*(?:§+|sections?|sec\.?)?\s*(\d[\w-]*)", "Delaware", "del. code tit. {}, § {}"),
    )
]


# How we write each state's citations ourselves. Someone who copies one we do not
# hold should hear that, not see laws that share its numbers.
_OURS = {
    "Alabama": r"ala\. code", "Alaska": r"alaska stat\.", "Arizona": r"ariz\. rev\. stat\.",
    "Arkansas": r"ark\. code ann\.", "California": r"cal\. [a-z.,&' ]+ code", "Colorado": r"colo\. rev\. stat\.",
    "Connecticut": r"conn\. gen\. stat\.", "Delaware": r"del\. code tit\. \w+,", "District of Columbia": r"d\.c\. code",
    "Florida": r"fla\. stat\.", "Hawaii": r"haw\. rev\. stat\.", "Idaho": r"idaho code", "Illinois": r"\d+ ilcs",
    "Indiana": r"ind\. code", "Iowa": r"iowa code", "Louisiana": r"la\. r\.s\.", "Maine": r"me\. rev\. stat\. tit\. [\w-]+,",
    "Maryland": r"md\. code ann\., [a-z.,&' -]+", "Massachusetts": r"mass\. gen\. laws ch\. \w+,", "Michigan": r"mich\. comp\. laws",
    "Minnesota": r"minn\. stat\.", "Mississippi": r"miss\. code ann\.", "Missouri": r"mo\. rev\. stat\.",
    "Montana": r"mont\. code ann\.", "Nebraska": r"neb\. rev\. stat\.", "Nevada": r"nev\. rev\. stat\.",
    "New Hampshire": r"n\.h\. rev\. stat\.", "New Jersey": r"n\.j\. stat\.", "New Mexico": r"n\.m\. stat\. ann\.",
    "New York": r"n\.y\. [a-z.,&' ]+ law", "North Carolina": r"n\.c\. gen\. stat\.", "North Dakota": r"n\.d\. cent\. code",
    "Ohio": r"ohio rev\. code", "Oklahoma": r"okla\. stat\. tit\. \w+,", "Oregon": r"or\. rev\. stat\.",
    "Rhode Island": r"r\.i\. gen\. laws", "South Carolina": r"s\.c\. code ann\.", "South Dakota": r"s\.d\. codified laws",
    "Tennessee": r"tenn\. code ann\.", "Texas": r"tex\. [a-z.,&' ]+ code", "Utah": r"utah code",
    "Vermont": r"vt\. stat\. ann\. tit\. \w+,", "Virginia": r"va\. code ann\.", "Washington": r"wash\. rev\. code",
    "West Virginia": r"w\. va\. code", "Wisconsin": r"wis\. stat\.", "Wyoming": r"wyo\. stat\.",
}
_WHOLE = [(re.compile(rf"({form}) (§ )?(\d[\w.:/,-]*?)(?:\([\w)(]*)?\.?", re.I), state) for state, form in _OURS.items()]


def read_state_citation(raw: str) -> tuple[str, str] | None:
    """The state, and the citation as we write it, in lowercase."""
    for pattern, state in _WHOLE:
        if m := pattern.fullmatch(raw.strip()):
            return state, f"{m[1]} {'' if state in ('Illinois', 'Louisiana') else '§ '}{m[3]}".lower()
    for pattern, state, form in _PATTERNS:
        if m := pattern.search(raw):
            return state, form.format(*(part.lower().rstrip(".-") for part in m.groups()))
    return None


def all_state_citations(text: str) -> list[tuple[int, str]]:
    """Every citation in a text: where it starts, and the citation as we write it, in lowercase."""
    return [
        (m.start(), form.format(*(part.lower().rstrip(".-") for part in m.groups())))
        for pattern, _, form in _PATTERNS
        for m in pattern.finditer(text)
        if m[0][0].isdigit() or m[0][0].isupper() and not re.match(r"[Oo]r\b", m[0])  # "or s. 775.083" is not ORS
    ]
