"""Turns what a person typed into a search plan. No database access here.

People type three kinds of thing into one box:
  a citation       "18 USC 1001", "Cal. Penal Code 187", "Florida 790.06"
  legal words      "burglary", "security deposit OR tenant deposit"
  plain questions  "can my landlord kick me out in Texas"
The third kind fails with plain keyword search because the law says "tenancy"
and "unlawful detainer", not "kick me out"; `PLAIN_TO_LEGAL` bridges that."""

import re
from dataclasses import dataclass, field

Phrase = tuple[str, ...]


@dataclass
class Group:
    """One idea: matches when any of its phrases appears."""

    phrases: list[Phrase]


@dataclass
class Plan:
    citations: list[str] = field(default_factory=list)  # exact citations to try, lowercase
    section_number: str | None = None
    section_words: list[str] = field(default_factory=list)  # words that must fit the section's citation
    alternatives: list[list[Group]] = field(default_factory=list)  # OR of ANDs
    excluded: list[Phrase] = field(default_factory=list)
    jurisdiction: str | None = None  # name of a jurisdiction the query itself mentions


# Everyday words -> words statutes use. Only ever widens a search; it never
# states what the law is.
PLAIN_TO_LEGAL: dict[str, list[str]] = {
    "kick me out": ["evict", "unlawful detainer", "summary ejectment", "forcible entry and detainer", "terminate tenancy"],
    "kicked out": ["evict", "unlawful detainer", "summary ejectment", "terminate tenancy"],
    "eviction": ["evict", "unlawful detainer", "summary ejectment", "forcible entry and detainer", "summary process"],
    "evict": ["unlawful detainer", "summary ejectment", "forcible entry and detainer", "summary process"],
    "evicted": ["evict", "unlawful detainer", "summary ejectment", "forcible entry and detainer", "summary process"],
    "landlord": ["lessor"], "tenant": ["lessee", "renter"], "renter": ["tenant", "lessee"],
    "rent increase": ["increase in rent", "increase rent", "raise the rent", "rental increase"],
    "raise my rent": ["increase in rent", "increase rent", "rent increase", "rental increase"],
    "raise the rent": ["increase in rent", "increase rent", "rent increase", "rental increase"],
    "security deposit": ["tenant deposit", "rental deposit"],
    "drunk driving": ["driving under the influence", "driving while intoxicated", "operating while intoxicated",
                      "operating under the influence", "driving while impaired", "under the influence"],
    "dui": ["driving under the influence", "driving while intoxicated", "operating while intoxicated",
            "operating under the influence", "driving while impaired", "under the influence"],
    "dwi": ["driving while intoxicated", "driving under the influence", "driving while impaired",
            "operating while intoxicated", "under the influence"],
    "speeding": ["speed limit", "maximum speed", "exceeding speed"],
    "hit and run": ["leaving scene", "duty to stop", "accident involving"],
    "weed": ["marijuana", "marihuana", "cannabis"], "pot": ["marijuana", "marihuana", "cannabis"],
    "marijuana": ["marihuana", "cannabis"], "cannabis": ["marijuana", "marihuana"],
    "gun": ["firearm", "handgun", "pistol", "weapon"], "guns": ["firearm", "handgun", "pistol", "weapon"],
    "carry a gun": ["carry concealed", "concealed weapon", "concealed handgun", "carrying firearm"],
    "concealed carry": ["concealed weapon", "concealed handgun", "carry concealed", "concealed firearm"],
    "stealing": ["theft", "larceny"], "steal": ["theft", "larceny"], "stole": ["theft", "larceny"],
    "shoplifting": ["retail theft", "larceny", "concealment of merchandise"],
    "theft": ["larceny", "stealing"],
    "murder": ["homicide"], "killing": ["homicide", "murder", "manslaughter"],
    "assault": ["battery"], "domestic violence": ["domestic abuse", "family violence", "domestic assault"],
    "restraining order": ["protective order", "protection order", "order of protection", "injunction for protection",
                          "domestic violence injunction"],
    "rape": ["sexual assault", "sexual battery"], "sex offender": ["sexual offender", "sexual predator"],
    "revenge porn": ["intimate image", "private images", "nonconsensual dissemination"],
    "fired": ["discharge", "termination of employment", "wrongful termination", "terminated"],
    "quit": ["resign", "separation from employment"],
    "minimum wage": ["wage rate"], "overtime": ["overtime compensation", "maximum hours"],
    "paycheck": ["wages", "payment of wages"], "last paycheck": ["final wages", "wages due", "unpaid wages"],
    "final paycheck": ["final wages", "wages due", "unpaid wages"],
    "pay me": ["payment of wages", "unpaid wages", "wages"],
    "boss": ["employer"], "job": ["employment"], "coworker": ["employee"],
    "sick leave": ["earned sick", "sick time", "paid leave"],
    "maternity leave": ["parental leave", "family leave", "pregnancy", "medical leave"],
    "unemployment": ["unemployment compensation", "unemployment insurance"],
    "hurt at work": ["workers compensation", "workmen's compensation", "occupational injury"],
    "injured at work": ["workers compensation", "workmen's compensation", "occupational injury"],
    "divorce": ["dissolution of marriage"], "child support": ["support of child", "support obligation"],
    "custody": ["parental responsibility", "conservatorship", "parenting time"],
    "child custody": ["custody", "parental responsibility", "conservatorship", "parenting time"],
    "alimony": ["spousal support", "spousal maintenance", "maintenance"],
    "make a will": ["execution of wills", "making a will", "testator", "testament"],
    "write a will": ["execution of wills", "making a will", "testator", "testament"],
    "inheritance": ["intestate", "descent and distribution", "heirs"],
    "dies without a will": ["intestate", "intestacy", "intestate succession"],
    "died without a will": ["intestate", "intestacy", "intestate succession"],
    "power of attorney": ["attorney in fact"],
    "record a phone call": ["interception of communications", "intercept wire", "wiretap", "eavesdropping", "wire communication"],
    "record a conversation": ["interception of communications", "intercept wire", "wiretap", "eavesdropping"],
    "recording conversations": ["interception of communications", "intercept wire", "wiretap", "eavesdropping"],
    "debt collector": ["debt collection", "collection agency"],
    "garnish": ["garnishment", "wage execution"], "garnished": ["garnishment", "wage execution"],
    "repossess": ["repossession", "take possession of collateral"], "repo": ["repossession"],
    "small claims": ["small claims court"], "sue": ["civil action", "cause of action"],
    "statute of limitations": ["limitation of actions", "time limitations", "limitations period", "period of limitation"],
    "expunge": ["expungement", "seal record", "sealing of records", "expunction"],
    "clear my record": ["expungement", "sealing of records", "expunction"],
    "criminal record": ["criminal history", "conviction record"],
    "jail": ["imprisonment", "confinement"], "prison": ["imprisonment"], "bail": ["pretrial release"],
    "lemon law": ["motor vehicle warranty", "new motor vehicle warranties", "nonconformity"],
    "used car": ["used motor vehicle"], "car": ["motor vehicle"], "cars": ["motor vehicle"],
    "drivers license": ["driver's license", "operator's license", "license to operate"],
    "driver's license": ["operator's license", "license to operate"],
    "car seat": ["child restraint", "child passenger"], "seat belt": ["safety belt", "seat belts"],
    "texting while driving": ["wireless communication device", "handheld device", "electronic communication device",
                              "text messaging"],
    "dog bite": ["dangerous dog", "vicious dog", "dog injury", "damage by dog", "dogs biting"],
    "food stamps": ["supplemental nutrition assistance"], "welfare": ["public assistance", "temporary assistance"],
    "disability": ["disabled", "handicap"], "service dog": ["service animal", "guide dog", "assistance animal"],
    "homeschool": ["home school", "home instruction", "home education"],
    "bullying": ["harassment and intimidation", "cyberbullying"],
    "abortion": ["termination of pregnancy"], "vote": ["voter", "elector"],
    "register to vote": ["voter registration", "registration of voters", "registration of electors"],
    "identity theft": ["identity fraud", "personal identifying information"],
    "scam": ["fraud", "deceptive practice"], "scammed": ["fraud", "deceptive practice"],
    "trespassing": ["trespass"], "noise": ["disturbing the peace", "loud"],
    "squatters rights": ["adverse possession"], "squatter": ["adverse possession", "unauthorized occupant"],
    "hoa": ["homeowners association", "common interest community", "property owners association"],
    "start a business": ["articles of organization", "certificate of formation", "business license"],
    "llc": ["limited liability company"], "airbnb": ["short term rental", "vacation rental", "transient lodging"],
    "fireworks": ["pyrotechnics"], "vape": ["electronic cigarette", "vapor product", "nicotine"],
    "drinking age": ["minimum age alcohol", "persons under twenty one", "underage"],
    "self defense": ["use of force", "justifiable use of force", "defense of person", "justification"],
    "stand your ground": ["no duty to retreat", "use of deadly force", "justifiable use of force"],
    "medical records": ["health care records", "patient records"], "privacy": ["confidential"],
    "lying to police": ["false report", "false statement"], "lie to the fbi": ["false statement", "statements or entries generally"],
}

# Words that carry no search meaning in a question about the law, on top of
# Postgres's own English stop words.
_NOISE = frozenset(
    """a about after all allowed allow am an and any anyone are as ask at be because been before being by can cant
    cannot could did do does doing dont explain for from get gets getting give go going got had happen happens has have
    help how i if im in into is it its ive just know law laws legal legally illegal let like long make many may me mean
    means much must my need needs new no not of off on one or our out over please put regarding right rights rule rules
    say says should so some someone somebody something state states statute statutes take tell than that the their them
    then there they thing things this to too under up us use used want was we were what whats when where which while who
    whom whose why will with without would you your""".split()
)

_ALIASES = {
    "washington dc": "District of Columbia", "washington d.c.": "District of Columbia", "d.c.": "District of Columbia",
    "dc": "District of Columbia", "nyc": "New York", "new york city": "New York", "ny": "New York",
    "n.y.": "New York", "nj": "New Jersey", "n.j.": "New Jersey", "calif": "California", "cali": "California",
    "tex": "Texas", "fla": "Florida", "u.s.": "United States", "federal": "United States",
}
_POSTAL = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "ID": "Idaho", "IL": "Illinois",
    "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska",
    "NV": "Nevada", "NH": "New Hampshire", "NM": "New Mexico", "NC": "North Carolina", "ND": "North Dakota",
    "OH": "Ohio", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}  # IN, OR, ME, HI and OK are ordinary words, so those states need their full name

_USC = re.compile(r"\b(\d{1,2})\s*u\.?\s?s\.?\s?c(?:ode|\.)?(?:\s?a\.?)?\s*(?:§+|sections?|sec\.?)?\s*(\d+[a-z]{0,3}(?:-\d+[a-z]*)*)", re.I)
_CFR = re.compile(r"\b(\d{1,2})\s*c\.?\s?f\.?\s?r\.?\s*(?:§+|part|sections?|sec\.?)?\s*(\d+(?:\.\d+[a-z]*(?:-\d+)*)?)", re.I)
_SECTION = re.compile(r"(?:§+|\bsections?|\bsec\.)\s*([0-9][\w.:/,-]*)|(?<![\w.])([0-9]+[\w]*(?:[.:/-][\w]+)*)", re.I)
_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def words(text: str) -> list[str]:
    return [w.replace("'", "") if w.endswith("'t") else w for w in _WORD.findall(text.lower().replace("’", "'"))]


def _find_jurisdiction(raw: str, names: list[str]) -> tuple[str | None, str]:
    """Returns the jurisdiction the text names, and the text without it."""
    options = [(n.lower(), n) for n in names] + [(a, n) for a, n in _ALIASES.items() if n in names]
    for needle, name in sorted(options, key=lambda o: -len(o[0])):
        m = re.search(rf"(?<![\w.]){re.escape(needle)}(?![\w])(?:'s)?", raw, re.I)
        if m:
            return name, f"{raw[: m.start()]} {raw[m.end():]}"
    if raw != raw.upper() or len(raw.split()) <= 4:
        for m in re.finditer(r"\b[A-Z]{2}\b", raw):
            if (name := _POSTAL.get(m[0])) in names:
                return name, f"{raw[: m.start()]} {raw[m.end():]}"
    return None, raw


def _groups(text: str) -> list[Group]:
    """Cuts one alternative into ideas, longest known phrase first."""
    quoted = [tuple(words(q)) for q in re.findall(r'"([^"]+)"', text)]
    groups = [Group([q]) for q in quoted if q]
    tokens = words(re.sub(r'"[^"]*"?', " ", text))
    i = 0
    loose: list[Group] = []
    while i < len(tokens):
        for size in range(min(5, len(tokens) - i), 0, -1):
            key = " ".join(tokens[i : i + size])
            if size > 1 and key in PLAIN_TO_LEGAL or size == 1 and key in PLAIN_TO_LEGAL and key not in _NOISE:
                loose.append(Group([tuple(key.split())] + [tuple(words(p)) for p in PLAIN_TO_LEGAL[key]]))
                i += size
                break
        else:
            if tokens[i] not in _NOISE:
                loose.append(Group([(tokens[i],)]))
            i += 1
    return groups + loose


def parse(raw: str, jurisdiction_names: list[str]) -> Plan:
    plan = Plan()
    raw = " ".join(raw.split())[:300]
    for pattern, reporter in ((_USC, "U.S.C."), (_CFR, "C.F.R.")):
        if m := pattern.search(raw):
            plan.citations.append(f"{m[1]} {reporter} § {m[2]}".lower())
    lowered = raw.lower().rstrip(".?")
    plan.citations.append(lowered)
    with_sign = re.sub(r"\s*(?:§+|\bsections?\b|\bsec\.)?\s*([0-9][\w.:/-]*)$", r" § \1", lowered)
    if with_sign not in plan.citations:
        plan.citations.append(with_sign)

    plan.jurisdiction, rest = _find_jurisdiction(raw, jurisdiction_names)
    if len(plan.citations) <= 2 and (found := list(_SECTION.finditer(rest))):
        m = found[-1]
        plan.section_number = (m[1] or m[2]).rstrip(".,:-/").lower()
        plan.section_words = [w for w in words(rest[: m.start()] + " " + rest[m.end():])
                              if w not in {"section", "sections", "sec", "the", "of", "and", "what", "is", "does", "say"}]

    text = re.sub(r"(?:^|\s)-(\"[^\"]+\"|\w+)", lambda m: (plan.excluded.append(tuple(words(m[1]))), " ")[1], rest)
    for part in re.split(r"\s+OR\s+|\s*\|\s*", text):
        if groups := _groups(part):
            plan.alternatives.append(groups)
    return plan


def compile_tsquery(groups: list[Group], weights: str = "") -> str:
    """Text for to_tsquery(). Words are [a-z0-9'] only, so it cannot be a
    syntax error whatever the person typed."""
    suffix = f":{weights}" if weights else ""

    def phrase(p: Phrase) -> str:
        parts = [f"'{w.replace(chr(39), chr(39) * 2)}'{suffix}" for w in p]
        return "(" + " <-> ".join(parts) + ")"

    return " & ".join("(" + " | ".join(phrase(p) for p in g.phrases) + ")" for g in groups)
