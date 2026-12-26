"""Turns what a person typed into a search plan. No database access here.

People type three kinds of thing into one box:
  a citation       "18 USC 1001", "Cal. Penal Code 187", "Florida 790.06"
  legal words      "burglary", "security deposit OR tenant deposit"
  plain questions  "can my landlord kick me out in Texas"
The third kind fails with plain keyword search because the law says "tenancy"
and "unlawful detainer", not "kick me out"; `PLAIN_TO_LEGAL` bridges that."""

import re
from dataclasses import dataclass, field

from app.services.state_citations import read_state_citation

Phrase = tuple[str, ...]


@dataclass
class Group:
    """One idea: matches when any of its phrases appears."""

    phrases: list[Phrase]


@dataclass
class Plan:
    citations: list[str] = field(default_factory=list)  # exact citations to try, lowercase
    sure_citation: str | None = None  # an unmistakable citation, such as 18 u.s.c. § 1001 or RCW 9A.32.030
    section_number: str | None = None
    section_words: list[str] = field(default_factory=list)  # words that must fit the section's citation
    alternatives: list[list[Group]] = field(default_factory=list)  # OR of ANDs
    excluded: list[Phrase] = field(default_factory=list)
    question: str = ""  # the query without the place, to search by meaning; empty when they asked for exact words
    said: str = ""  # every word typed but the place, to look up well-known laws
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
                      "operating under the influence", "driving while impaired", "influence of alcohol", "influence of intoxicating liquor", "operating vehicle under the influence"],
    "dui": ["driving under the influence", "driving while intoxicated", "operating while intoxicated",
            "operating under the influence", "driving while impaired", "influence of alcohol", "influence of intoxicating liquor", "operating vehicle under the influence"],
    "dwi": ["driving while intoxicated", "driving under the influence", "driving while impaired",
            "operating while intoxicated", "influence of alcohol", "influence of intoxicating liquor"],
    "speeding": ["speed limit", "maximum speed", "speed restrictions", "exceeding speed"],
    "speeding ticket": ["speeding", "speed limit", "maximum speed", "speed restrictions", "exceeding speed"],
    "hit and run": ["leaving scene", "crash involving", "duty upon striking", "duty to stop", "accident involving"],
    "helmet": ["protective headgear"],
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
    "workers comp": ["workers compensation", "workmen's compensation", "workers' compensation"],
    "change my name": ["change of name", "name change"], "name change": ["change of name"],
    "tax evasion": ["evade tax", "attempt to evade", "tax fraud"],
    "hurt at work": ["workers compensation", "workmen's compensation", "occupational injury"],
    "injured at work": ["workers compensation", "workmen's compensation", "occupational injury"],
    "prenuptial agreement": ["premarital agreement", "antenuptial agreement"], "prenup": ["premarital agreement", "antenuptial agreement"],
    "get married": ["marriage license", "age of consent to marriage", "marry"], "how old": ["minimum age", "years of age"],
    "noncompete": ["covenant not to compete", "noncompetition", "restrictive covenant"],
    "car theft": ["motor vehicle theft", "theft of a motor vehicle", "theft of vehicle", "unauthorized use of a vehicle"],
    "divorce": ["dissolution of marriage"], "child support": ["support of child", "support obligation"],
    "custody": ["parental responsibility", "conservatorship", "parenting time"],
    "child custody": ["custody", "parental responsibility", "conservatorship", "parenting time"],
    "alimony": ["spousal support", "spousal maintenance", "maintenance"],
    "make a will": ["execution of wills", "making a will", "testator", "testament"],
    "write a will": ["execution of wills", "making a will", "testator", "testament"],
    "inheritance": ["intestate", "descent and distribution", "heirs"],
    "dies without a will": ["intestate", "intestacy", "intestate succession", "course of descents", "descent and distribution"],
    "died without a will": ["intestate", "intestacy", "intestate succession", "course of descents", "descent and distribution"],
    "power of attorney": ["attorney in fact"],
    "record a phone call": ["interception of wire", "disclosure of wire","interception of communications", "intercept wire", "wiretap", "eavesdropping", "wire communication"],
    "record a conversation": ["confidential communication", "recording of communications", "interception of communications", "intercept wire", "wiretap", "eavesdropping"],
    "recording conversations": ["confidential communication", "recording of communications", "interception of communications", "intercept wire", "wiretap", "eavesdropping"],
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
    "dog bite": ["bitten by dog", "bite of a dog", "injury by dog", "injury caused by dog", "dangerous dog", "vicious dog", "dog injury", "damage by dog", "dogs biting"],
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
    "car insurance": ["motor vehicle insurance", "motor vehicle liability", "financial responsibility", "liability insurance"],
    "auto insurance": ["motor vehicle insurance", "motor vehicle liability", "financial responsibility", "liability insurance"],
    "i have to sue": ["limitation of actions", "time of commencing actions", "limitations period", "period of limitation"],
    "recording someone": ["eavesdropping", "interception of communications", "intercept wire", "wiretap", "confidential communication"],
    "recorded me": ["eavesdropping", "interception of communications", "intercept wire", "wiretap", "confidential communication"],
    "landlord come in": ["landlord's right to enter", "access by landlord", "landlord may enter", "right of entry", "right of access"],
    "landlord enter": ["landlord's right to enter", "access by landlord", "landlord may enter", "right of entry", "right of access"],
    "utilities": ["utility service", "essential services"], "shut off": ["interrupt", "terminate", "discontinue", "diminish"],
    "threatening": ["threat", "threaten"], "lying to police": ["false report", "false statement"], "lying": ["false statement", "statements or entries generally"],
    "lie to": ["false statement", "statements or entries generally"], "fbi": ["federal bureau of investigation", "jurisdiction of the executive"],
}

# Federal laws people know by a name or an idea that the text itself does not
# use. Shown first only when no state is chosen, and only as a pointer: the
# reader gets the law's own words. Each was checked against the loaded text.
LANDMARKS: dict[str, list[str]] = {
    "free speech": ["U.S. Const. amend. I"], "freedom of speech": ["U.S. Const. amend. I"],
    "freedom of religion": ["U.S. Const. amend. I"], "freedom of the press": ["U.S. Const. amend. I"],
    "right to protest": ["U.S. Const. amend. I"], "bear arms": ["U.S. Const. amend. II"],
    "search and seizure": ["U.S. Const. amend. IV"], "search warrant": ["U.S. Const. amend. IV"],
    "police search": ["U.S. Const. amend. IV"], "search my car": ["U.S. Const. amend. IV"],
    "search my house": ["U.S. Const. amend. IV"], "search my home": ["U.S. Const. amend. IV"],
    "search my phone": ["U.S. Const. amend. IV"], "remain silent": ["U.S. Const. amend. V"],
    "self incrimination": ["U.S. Const. amend. V"], "double jeopardy": ["U.S. Const. amend. V"],
    "plead the fifth": ["U.S. Const. amend. V"], "eminent domain": ["U.S. Const. amend. V"],
    "due process": ["U.S. Const. amend. V", "U.S. Const. amend. XIV"], "speedy trial": ["U.S. Const. amend. VI", "18 U.S.C. § 3161"],
    "right to a lawyer": ["U.S. Const. amend. VI"], "right to an attorney": ["U.S. Const. amend. VI"],
    "cruel and unusual": ["U.S. Const. amend. VIII"], "slavery": ["U.S. Const. amend. XIII"],
    "equal protection": ["U.S. Const. amend. XIV"], "birthright citizenship": ["U.S. Const. amend. XIV", "8 U.S.C. § 1401"],
    "overtime": ["29 U.S.C. § 207"], "minimum wage": ["29 U.S.C. § 206"], "child labor": ["29 U.S.C. § 212"],
    "family medical leave": ["29 U.S.C. § 2612", "29 U.S.C. § 2611"], "fmla": ["29 U.S.C. § 2612", "29 U.S.C. § 2611"],
    "family and medical leave": ["29 U.S.C. § 2612", "29 U.S.C. § 2611"], "maternity leave": ["29 U.S.C. § 2612"],
    "workplace discrimination": ["42 U.S.C. § 2000e-2"], "job discrimination": ["42 U.S.C. § 2000e-2"],
    "employment discrimination": ["42 U.S.C. § 2000e-2"], "sexual harassment at work": ["42 U.S.C. § 2000e-2"],
    "age discrimination": ["29 U.S.C. § 623"], "equal pay": ["29 U.S.C. § 206"], "form a union": ["29 U.S.C. § 157"],
    "join a union": ["29 U.S.C. § 157"], "unsafe workplace": ["29 U.S.C. § 654"], "osha": ["29 U.S.C. § 654"],
    "service dog": ["42 U.S.C. § 12182", "28 C.F.R. § 36.302"], "service animal": ["42 U.S.C. § 12182", "28 C.F.R. § 36.302"],
    "ada": ["42 U.S.C. § 12112", "42 U.S.C. § 12182"], "disability discrimination": ["42 U.S.C. § 12112", "42 U.S.C. § 12182"],
    "housing discrimination": ["42 U.S.C. § 3604"], "fair housing": ["42 U.S.C. § 3604"], "title ix": ["20 U.S.C. § 1681"],
    "special education": ["20 U.S.C. § 1412", "20 U.S.C. § 1414"], "iep": ["20 U.S.C. § 1414"],
    "school records": ["20 U.S.C. § 1232g"], "ferpa": ["20 U.S.C. § 1232g"], "hipaa": ["45 C.F.R. § 164.502"],
    "debt collector": ["15 U.S.C. § 1692d", "15 U.S.C. § 1692c"], "debt collection": ["15 U.S.C. § 1692d", "15 U.S.C. § 1692c"],
    "credit report": ["15 U.S.C. § 1681i", "15 U.S.C. § 1681b"], "robocalls": ["47 U.S.C. § 227"], "robocall": ["47 U.S.C. § 227"],
    "sue the police": ["42 U.S.C. § 1983"], "police brutality": ["42 U.S.C. § 1983", "18 U.S.C. § 242"],
    "civil rights violation": ["42 U.S.C. § 1983"], "lie to the fbi": ["18 U.S.C. § 1001"], "lying to the fbi": ["18 U.S.C. § 1001"],
    "whistleblower": ["5 U.S.C. § 2302"], "vote for women": ["U.S. Const. amend. XIX"],
    "women vote": ["U.S. Const. amend. XIX"], "military draft": ["50 U.S.C. § 3802"], "selective service": ["50 U.S.C. § 3802"],
    "counterfeit money": ["18 U.S.C. § 471", "18 U.S.C. § 472"], "mail fraud": ["18 U.S.C. § 1341"], "wire fraud": ["18 U.S.C. § 1343"], "tax evasion": ["26 U.S.C. § 7201"],
    "social security disability": ["42 U.S.C. § 423"], "insider trading": ["15 U.S.C. § 78j"], "fair use": ["17 U.S.C. § 107"], "copyright": ["17 U.S.C. § 106", "17 U.S.C. § 107"], "asylum": ["8 U.S.C. § 1158"],
    "naturalization": ["8 U.S.C. § 1427"], "voting discrimination": ["52 U.S.C. § 10301"],
    "someone else's mail": ["18 U.S.C. § 1702"], "steal mail": ["18 U.S.C. § 1708"], "stole my mail": ["18 U.S.C. § 1708"],
    "stealing mail": ["18 U.S.C. § 1708"], "threatening the president": ["18 U.S.C. § 871"], "threaten the president": ["18 U.S.C. § 871"],
    "wage garnishment": ["15 U.S.C. § 1673"], "garnish my wages": ["15 U.S.C. § 1673"], "garnish wages": ["15 U.S.C. § 1673"],
    "drone": ["49 U.S.C. § 44809", "14 C.F.R. § 107.12"], "drones": ["49 U.S.C. § 44809", "14 C.F.R. § 107.12"],
    "cash into the country": ["31 U.S.C. § 5316"], "cash through customs": ["31 U.S.C. § 5316"], "traveling with cash": ["31 U.S.C. § 5316"],
    "refused my loan": ["15 U.S.C. § 1691", "42 U.S.C. § 3605"], "denied a loan": ["15 U.S.C. § 1691"], "denied me a loan": ["15 U.S.C. § 1691"],
    "credit discrimination": ["15 U.S.C. § 1691"], "lending discrimination": ["15 U.S.C. § 1691", "42 U.S.C. § 3605"],
    "job back after military": ["38 U.S.C. § 4312", "38 U.S.C. § 4313"], "userra": ["38 U.S.C. § 4312", "38 U.S.C. § 4313"],
    "credit card bill": ["15 U.S.C. § 1666"], "billing error": ["15 U.S.C. § 1666"], "miranda": ["U.S. Const. amend. V"],
    "buy a handgun": ["18 U.S.C. § 922"], "buy a gun": ["18 U.S.C. § 922"], "buying a gun": ["18 U.S.C. § 922"],
    "public records request": ["5 U.S.C. § 552"], "foia": ["5 U.S.C. § 552"], "emergency room": ["42 U.S.C. § 1395dd"],
    "student loan bankruptcy": ["11 U.S.C. § 523"], "bankruptcy": ["11 U.S.C. § 109", "11 U.S.C. § 362"],
}

# California heads most sections with the name of their chapter ("Hiring of Real
# Property"), so the heading steps cannot find the ones people ask for most.
STATE_LANDMARKS: dict[str, dict[str, list[str]]] = {
    "California": {
        "security deposit": ["Cal. Civ. Code § 1950.5"],
        "i have to sue": ["Cal. Civ. Proc. Code § 335.1"], "personal injury": ["Cal. Civ. Proc. Code § 335.1"],
        "rent increase": ["Cal. Civ. Code § 1947.12"], "raise the rent": ["Cal. Civ. Code § 1947.12"],
        "raise my rent": ["Cal. Civ. Code § 1947.12"],
        "eviction": ["Cal. Civ. Proc. Code § 1161", "Cal. Civ. Code § 1946.2"],
        "evict": ["Cal. Civ. Proc. Code § 1161", "Cal. Civ. Code § 1946.2"],
        "landlord enter": ["Cal. Civ. Code § 1954"], "landlord come in": ["Cal. Civ. Code § 1954"],
        "dui": ["Cal. Veh. Code § 23152"], "drunk driving": ["Cal. Veh. Code § 23152"],
        "minimum wage": ["Cal. Lab. Code § 1182.12"],
    },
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

# Words around a section number that name no particular code.
_CITATION_NOISE = frozenset("""section sections sec the of and what is does say statute statutes stat law laws code revised
    annotated compiled general""".split())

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
# In small letters only these are safe anywhere ("la" and "pa" are words);
# the rest count at the end, after "in".
_CLEAR_IN_LOWERCASE = frozenset("tx fl nj nc nv nm nh ky tn mn wi wv wy ut vt ri sc sd ks az".split())
_LOWERCASE_POSTAL = re.compile(r"\bin ([a-z]{2})(?=[.?! ]*$)|\b([a-z]{2})\b")

_USC = re.compile(r"\b(\d{1,2})\s*u\.?\s?s\.?\s?c(?:ode|\.)?(?:\s?a\.?)?\s*(?:§+|sections?|sec\.?)?\s*(\d+[a-z]{0,3}(?:-\d+[a-z]*)*)", re.I)
_CFR = re.compile(r"\b(\d{1,2})\s*c\.?\s?f\.?\s?r\.?\s*(?:§+|part|sections?|sec\.?)?\s*(\d+(?:\.\d+[a-z]*(?:-\d+)*)?)", re.I)
_SECTION = re.compile(r"(?:§+|\bsections?|\bsec\.)\s*([0-9][\w.:/,-]*)|(?<![\w.])([0-9]+[\w]*(?:[.:/-][\w]+)*)", re.I)
_ORDINALS = {word: n for n, word in enumerate(
    ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth "
     "sixteenth seventeenth eighteenth nineteenth twentieth twenty-first twenty-second twenty-third twenty-fourth "
     "twenty-fifth twenty-sixth twenty-seventh").split(), start=1)}
_AMENDMENT = re.compile(rf"\b(?:({'|'.join(sorted(_ORDINALS, key=len, reverse=True))}|\d{{1,2}})(?:st|nd|rd|th)?\s+amendment"
                        r"|amendment\s+(\d{1,2}))\b", re.I)
# How each constitution we may hold is cited: "Tex. Const. art. 1, § 8".
_CONST_ABBREVIATIONS = dict(pair.split("=") for pair in (
    "Alabama=Ala.|Alaska=Alaska|Arizona=Ariz.|Arkansas=Ark.|California=Cal.|Colorado=Colo.|Connecticut=Conn.|Delaware=Del.|"
    "Florida=Fla.|Georgia=Ga.|Hawaii=Haw.|Idaho=Idaho|Illinois=Ill.|Indiana=Ind.|Iowa=Iowa|Kansas=Kan.|Kentucky=Ky.|"
    "Louisiana=La.|Maine=Me.|Maryland=Md.|Massachusetts=Mass.|Michigan=Mich.|Minnesota=Minn.|Mississippi=Miss.|Missouri=Mo.|"
    "Montana=Mont.|Nebraska=Neb.|Nevada=Nev.|New Hampshire=N.H.|New Jersey=N.J.|New Mexico=N.M.|New York=N.Y.|"
    "North Carolina=N.C.|North Dakota=N.D.|Ohio=Ohio|Oklahoma=Okla.|Oregon=Or.|Pennsylvania=Pa.|Rhode Island=R.I.|"
    "South Carolina=S.C.|South Dakota=S.D.|Tennessee=Tenn.|Texas=Tex.|United States=U.S.|Utah=Utah|Vermont=Vt.|Virginia=Va.|"
    "Washington=Wash.|West Virginia=W. Va.|Wisconsin=Wis.|Wyoming=Wyo.").split("|"))
_CONST = re.compile(r"\bconst(?:itution\b|\.|\b)", re.I)
_ARTICLE = re.compile(r"\bart(?:icle|\.)?\s*([ivxlc]+|\d{1,2})(-?[a-z])?\b", re.I)
_CONST_SECTION = re.compile(r"(?:§+|\bsec(?:tion|\.)?)\s*(\d+(?:[\w-]|\.(?=\d))*)", re.I)
_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def words(text: str) -> list[str]:
    return [w.replace("'", "") if w.endswith("'t") else w for w in _WORD.findall(text.lower().replace("’", "'"))]


# "VA disability benefits" is about Veterans Affairs, not Virginia.
_VETERANS_AFFAIRS = re.compile(
    r"\bva(?= (?:disability|disabled|benefits?|(?:home )?loans?|hospitals?|pension|claims?|rating|medical|health|appeals?|compensation)\b)", re.I)


def _find_jurisdiction(raw: str, names: list[str]) -> tuple[str | None, str]:
    """Returns the jurisdiction the text names, and the text without it."""
    raw = _VETERANS_AFFAIRS.sub("veterans", raw)
    options = [(n.lower(), n) for n in names] + [(a, n) for a, n in _ALIASES.items() if n in names]
    for needle, name in sorted(options, key=lambda o: -len(o[0])):
        m = re.search(rf"(?<![\w.]){re.escape(needle)}(?![\w])(?:'s)?", raw, re.I)
        if m:
            return name, f"{raw[: m.start()]} {raw[m.end():]}"
    if raw != raw.upper() or len(raw.split()) <= 4:
        for m in re.finditer(r"\b[A-Z]{2}\b", raw):
            if (name := _POSTAL.get(m[0])) in names:
                return name, f"{raw[: m.start()]} {raw[m.end():]}"
    for m in _LOWERCASE_POSTAL.finditer(raw):
        code = m[1] or m[2]
        if (m[1] or code in _CLEAR_IN_LOWERCASE) and (name := _POSTAL.get(code.upper())) in names:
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


def _roman(n: int) -> str:
    return "X" * (n // 10) + ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")[n % 10]


def _constitution_citations(raw: str, jurisdiction: str | None) -> list[str]:
    """What "article 1, section 8 of the Texas constitution" is called in our
    data. States number their articles 1 or I, so both are tried."""
    state, section = _CONST_ABBREVIATIONS.get(jurisdiction or "United States"), _CONST_SECTION.search(raw)
    if not (state and _CONST.search(raw)):
        return []
    section_part = f"§ {section[1]}" if section else ""
    if not (article := _ARTICLE.search(raw)):
        return [f"{state} const. {section_part}".lower()] if section else []
    number, letter = article[1].lower(), (article[2] or "").lower()
    if number.isdigit():
        names = [number, _roman(int(number)).lower()]
    else:
        names = [number, *(str(n) for n in range(1, 40) if _roman(n).lower() == number)]
    return [f"{state} const. art. {n}{letter}{', ' if section else ''}{section_part}".lower() for n in names]


def parse(raw: str, jurisdiction_names: list[str]) -> Plan:
    plan = Plan()
    raw = re.sub("[‐‑‒–—−]", "-", " ".join(raw.split()))[:300]
    for pattern, reporter in ((_USC, "U.S.C."), (_CFR, "C.F.R.")):
        if m := pattern.search(raw):
            plan.sure_citation = f"{m[1]} {reporter} § {m[2]}".lower()
            plan.citations.append(plan.sure_citation)
    state_citation = None if plan.sure_citation else read_state_citation(raw)
    if state_citation and state_citation[0] in jurisdiction_names:
        plan.jurisdiction, plan.sure_citation = state_citation
        plan.citations.append(plan.sure_citation)
        return plan
    if m := _AMENDMENT.search(re.sub(r"twenty\s+", "twenty-", raw, flags=re.I)):
        found = (m[1] or m[2]).lower()
        if 1 <= (n := _ORDINALS.get(found) or int(found)) <= 27:
            plan.citations.append(f"u.s. const. amend. {_roman(n)}".lower())
    lowered = raw.lower().rstrip(".?")
    plan.citations.append(lowered)
    with_sign = re.sub(r"\s*(?:§+|\bsections?\b|\bsec\.)?\s*([0-9][\w.:/-]*)$", r" § \1", lowered)
    if with_sign not in plan.citations:
        plan.citations.append(with_sign)

    plan.jurisdiction, rest = _find_jurisdiction(raw, jurisdiction_names)
    plan.citations += _constitution_citations(raw, plan.jurisdiction)
    if len(plan.citations) <= 2 and (found := list(_SECTION.finditer(rest))):
        m = found[-1]
        plan.section_number = (m[1] or m[2]).rstrip(".,:-/").lower()
        plan.section_words = [w for w in words(rest[: m.start()] + " " + rest[m.end():])
                              if w not in _CITATION_NOISE]

    text = re.sub(r"(?:^|\s)-(\"[^\"]+\"|\w+)", lambda m: (plan.excluded.append(tuple(words(m[1]))), " ")[1], rest)
    for part in re.split(r"\s+OR\s+|\s*\|\s*", text):
        if groups := _groups(part):
            plan.alternatives.append(groups)
    if len(plan.alternatives) == 1 and not plan.excluded and '"' not in rest:
        plan.question = re.sub(r"\s+in$", "", " ".join(rest.split()).rstrip(".?! "), flags=re.I)
    plan.said = f" {' '.join(words(rest))} "
    return plan


def landmarks(said: str, place: str | None) -> list[str]:
    """Citations of the well-known laws for what was said, lowercase: a
    state's own when a place is chosen, federal ones when none is."""
    known = STATE_LANDMARKS.get(place, {}) if place else LANDMARKS
    for name in sorted(known, key=len, reverse=True):
        if f" {name} " in said:
            return [c.lower() for c in known[name]]
    return []


def compile_tsquery(groups: list[Group], weights: str = "") -> str:
    """Text for to_tsquery(). Words are [a-z0-9'] only, so it cannot be a
    syntax error whatever the person typed."""
    suffix = f":{weights}" if weights else ""

    def phrase(p: Phrase) -> str:
        parts = [f"'{w.replace(chr(39), chr(39) * 2)}'{suffix}" for w in p]
        return "(" + " <-> ".join(parts) + ")"

    return " & ".join("(" + " | ".join(phrase(p) for p in g.phrases) + ")" for g in groups)
