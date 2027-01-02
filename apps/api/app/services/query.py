"""Turns what a person typed into a search plan. No database access here.

People type three kinds of thing into one box:
  a citation       "18 USC 1001", "Cal. Penal Code 187", "Florida 790.06"
  legal words      "burglary", "security deposit OR tenant deposit"
  plain questions  "can my landlord kick me out in Texas"
The third kind fails with plain keyword search because the law says "tenancy"
and "unlawful detainer", not "kick me out"; `PLAIN_TO_LEGAL` bridges that."""

import re
from dataclasses import dataclass, field

from app.services.main_laws import laws_for
from app.services.state_citations import read_state_citation
from app.services.topic_directory import TOPICS, citations_of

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
    named_section: tuple[str, list[str]] | None = None  # the same two, from the middle of a story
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
    # Not "lessor" or "lessee": those are mostly about leasing goods.
    "landlord": [], "tenant": ["renter"], "renter": ["tenant"],
    "lease": ["rental agreement", "residential tenancy"], "apartment": ["dwelling unit", "residential premises", "rental unit"],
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
    # Homes and neighbors
    "bed bugs": ["bedbug", "bedbugs", "bedbug infestation"], "roaches": ["vermin", "infestation", "pests"],
    "mold": ["fit premises", "habitable"], "no heat": ["essential services", "heat", "habitable"],
    "withhold rent": ["rent withholding", "repair and deduct"], "stop paying rent": ["rent withholding", "repair and deduct"],
    "breaking a lease": ["early termination", "termination of rental agreement", "termination of lease"],
    "break my lease": ["early termination", "termination of rental agreement", "termination of lease"],
    "break a lease": ["early termination", "termination of rental agreement", "termination of lease"],
    "changed the locks": ["lockout", "unlawful ouster", "exclusion of tenant", "prohibited practices"],
    "locked me out": ["lockout", "unlawful ouster", "exclusion of tenant", "prohibited practices"],
    "deposit back": ["return of deposit", "security deposit", "tenant deposit"], "kept my deposit": ["security deposit", "return of deposit"],
    "turned off": ["diminution of services", "interruption of services", "termination of utility service"],
    "shut off my": ["diminution of services", "interruption of services", "termination of utility service"],
    "foreclosed": ["foreclosure", "foreclosure sale"], "roommate": ["cotenant", "occupant", "guest"],
    "neighbor's tree": ["line trees", "encroaching", "boundary trees"], "fence": ["partition fence", "division fence"],
    "loud music": ["noise", "disorderly conduct", "disturbing the peace"], "loud party": ["disturbing the peace", "disorderly conduct"],
    "disturbing the peace": ["disorderly conduct", "breach of the peace", "public peace"],
    # Family
    "legal separation": ["divorce from bed and board", "separate maintenance", "decree of separation"],
    "separated": ["living separate and apart", "separation"],
    "prove paternity": ["paternity", "parentage"], "dna test": ["genetic testing", "paternity"],
    "see my kids": ["parenting time", "possession of child", "visitation"], "visitation": ["parenting time", "possession of or access to"],
    "grandparents": ["grandparent", "grandparenting time", "grandparent visitation"],
    "unfit mother": ["unfit parent", "termination of parental rights"], "unfit parent": ["termination of parental rights"],
    "full custody": ["sole custody", "custody of child", "parental responsibility"],
    "adopt my stepchild": ["stepparent adoption", "adoption by stepparent"], "stepchild": ["stepparent", "stepparent adoption"],
    "emancipation": ["emancipation of minor", "removal of disabilities"],
    "common law marriage": ["informal marriage", "marriage without formalities"],
    "cousins": ["prohibited marriages", "consanguinity", "incestuous marriage"], "annulment": ["void marriage", "voidable marriage"],
    "foster care": ["foster home", "out-of-home placement"], "child abuse": ["child neglect", "mandatory reporting", "abused or neglected child"],
    "skipping school": ["truancy", "compulsory attendance", "habitual truant"], "truant": ["truancy", "compulsory attendance"],
    "spanking": ["corporal punishment"], "hit my child": ["corporal punishment"],
    # Work
    "break time": ["rest period", "meal period"], "lunch break": ["meal period", "rest period"], "breaks": ["meal period", "rest period"],
    "nursing mothers": ["express milk", "expressing milk", "lactation"], "breastfeeding": ["express milk", "breast-feeding", "lactation"],
    "pump at work": ["express milk", "expressing milk", "lactation"],
    "pto": ["vacation pay", "accrued vacation", "paid time off"], "paid time off": ["vacation pay", "accrued vacation"],
    "tipout": ["tip pooling", "gratuities", "tip credit"], "tips": ["gratuities", "tip credit"], "off the clock": ["hours worked", "unpaid wages", "overtime compensation"],
    "laid off": ["layoff", "mass layoff", "plant closing"], "pregnant": ["pregnancy", "pregnant workers"],
    "lie detector": ["polygraph"], "drug test": ["drug testing", "controlled substance test"],
    "background check": ["criminal history record", "consumer report"], "work permit": ["employment certificate", "employment of minors"],
    "workers comp": ["workers compensation", "workmen's compensation", "workers' compensation", "injured employee"],
    # Driving
    "breathalyzer": ["chemical test", "breath test", "implied consent"], "breath test": ["chemical test", "implied consent"],
    "open beer": ["open container", "alcoholic beverage in motor vehicle"], "open container": ["open alcoholic beverage", "alcoholic beverage in motor vehicle"],
    "street racing": ["racing on highways", "drag racing", "speed contest"], "ran a red light": ["traffic control signal", "steady red"],
    "red light": ["traffic control signal", "steady red"], "school bus": ["stopped school bus", "overtaking school bus"],
    "broke into my car": ["unlawful entry into a motor vehicle", "burglary of vehicle", "breaking and entering vehicle", "auto burglary"],
    "suspended license": ["driving while suspended", "license suspended", "license revoked"],
    "license suspended": ["driving while suspended", "suspension of license"], "handicapped spot": ["disabled parking", "accessible parking", "parking for persons with disabilities"],
    "handicap parking": ["disabled parking", "accessible parking", "parking for persons with disabilities"],
    "abandoned car": ["abandoned vehicle", "abandoned motor vehicle"], "towed": ["towing", "impounded vehicle", "nonconsensual tow"],
    "without a license": ["unlicensed", "license required"], "tinted windows": ["window tint", "sunscreening", "window glazing"],
    # Crimes and courts
    "pickpocket": ["jostling", "larceny from the person", "theft from the person"], "vandalism": ["criminal mischief", "malicious mischief", "criminal damage to property"],
    "graffiti": ["defacement", "criminal mischief", "criminal damage to property"], "spray paint": ["graffiti", "defacement", "criminal damage to property"],
    "fake id": ["false identification", "fictitious identification", "fraudulent identification card"],
    "breaking into": ["burglary", "breaking and entering", "unlawful entry"], "broke into": ["burglary", "breaking and entering", "unlawful entry"],
    "bar fight": ["simple assault", "affray", "disorderly conduct", "mutual combat"], "beat up": ["assault", "battery"], "hits me": ["domestic violence", "assault", "battery"],
    "threats": ["terroristic threats", "criminal threats", "harassment"], "threatened": ["terroristic threats", "criminal threats", "menacing"],
    "stalker": ["stalking", "harassment"], "hacking": ["computer trespass", "unauthorized access", "computer crime", "computer fraud"],
    "hacked": ["computer trespass", "unauthorized access", "computer crime", "computer fraud"],
    "animal cruelty": ["cruelty to animals", "mistreatment of animals"], "animal abuse": ["cruelty to animals", "mistreatment of animals"],
    "drug possession": ["possession of controlled substance"], "cocaine": ["controlled substance", "narcotic drug"], "heroin": ["controlled substance", "narcotic drug"],
    "meth": ["methamphetamine", "controlled substance"], "fentanyl": ["controlled substance", "narcotic drug"],
    "drug dealing": ["delivery of controlled substance", "distribution of controlled substance"],
    "prescription pills": ["controlled substance", "prescription drug"], "nudes": ["intimate image", "private images", "nonconsensual dissemination"],
    "nude photos": ["intimate image", "private images", "nonconsensual dissemination"],
    "sexting": ["electronic transmission of images", "sexually explicit image"], "statutory rape": ["unlawful sexual conduct with minor", "age of consent", "sexual assault of a child"],
    "arrested": ["arrest"], "public defender": ["appointment of counsel", "indigent defendant"], "jury duty": ["juror", "jury service"],
    "probation": ["community supervision", "conditions of probation"], "parole": ["supervised release"], "ankle monitor": ["electronic monitoring"],
    "took my cash": ["forfeiture", "seizure of property"], "lie under oath": ["perjury", "false swearing"], "bribe": ["bribery"],
    "restitution": ["reparation to victim"], "peeping tom": ["voyeurism", "invasion of privacy"], "public intoxication": ["drunkenness", "intoxicated in public"],
    # Death and property
    "living will": ["advance directive", "directive to physicians", "declaration relating to life-sustaining"],
    "do not resuscitate": ["out-of-hospital do-not-resuscitate", "resuscitation orders", "advance directive"],
    "without probate": ["affidavit for collection", "collection of personal property by affidavit", "small estate affidavit"],
    "small estate": ["collection of personal property by affidavit", "summary administration", "small estate affidavit"],
    "contest a will": ["will contest", "contest of will", "validity of will"], "executor": ["personal representative"],
    "debts when i die": ["claims against estate", "creditors claims"], "guardianship": ["guardian", "conservatorship"],
    "elderly": ["elder", "vulnerable adult", "older adult"], "nursing home": ["long-term care facility", "skilled nursing facility"],
    # Money and business
    "payday loan": ["deferred deposit", "deferred presentment", "consumer credit"], "loan shark": ["usury", "criminal usury"],
    "interest rate": ["usury", "maximum rate"], "contractor took my money": ["home improvement contract", "contractor license", "construction fraud"],
    "homemade food": ["cottage food"], "food truck": ["mobile food", "mobile food unit", "mobile food service"],
    "cooling off": ["right to cancel", "cancellation of sale", "home solicitation sale"], "refund": ["return of merchandise", "refund policy"],
    "gift card": ["gift certificate"], "telemarketers": ["telephone solicitation", "telemarketing"], "spam calls": ["telephone solicitation", "robocalls"],
    "subscription": ["automatic renewal", "negative option"], "used car dealer": ["motor vehicle dealer", "deceptive trade practices"],
    "without my permission": ["without consent", "unauthorized"], "used my credit card": ["unauthorized use of credit card", "credit card fraud"],
    "price gouging": ["excessive prices", "unconscionable prices"], "pyramid scheme": ["pyramid promotional scheme", "chain distributor"],
    # Government and federal
    "green card": ["lawful permanent resident", "adjustment of status", "permanent resident"], "deported": ["removal", "deportable aliens"],
    "deportation": ["removal", "deportable aliens"], "overstayed": ["unlawful presence", "nonimmigrant"], "visa": ["nonimmigrant"],
    "citizenship test": ["naturalization", "understanding of english language history principles"], "social security": ["old-age survivors disability insurance"],
    "across the border": ["import", "importation"], "wheelchair ramp": ["architectural barriers", "accessibility", "public accommodations"],
    "copyrighted": ["copyright registration"], "copy music": ["copyright infringement"], "pirated": ["copyright infringement"], "airline lost my": ["baggage liability"], "flight cancelled": ["airline refunds", "cancelled flights"],
    "women's sports": ["sex discrimination athletics", "athletics"], "bullied": ["harassment intimidation or bullying"], "voter id": ["voter identification", "proof of identification"],
    "absentee ballot": ["absentee voting", "vote by mail", "mail ballot"], "vote by mail": ["absentee ballot", "mail ballot"],
    "rainwater": ["precipitation", "rain barrel", "rainwater collection"], "metal detecting": ["archaeological resources", "treasure"],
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
    "student loan bankruptcy": ["11 U.S.C. § 523"], "cruel punishment": ["U.S. Const. amend. VIII"], "hacking": ["18 U.S.C. § 1030"], "hacked my computer": ["18 U.S.C. § 1030"],
    "lie detector": ["29 U.S.C. § 2002"], "polygraph": ["29 U.S.C. § 2002"], "military loan": ["10 U.S.C. § 987"],
    "cooling off": ["16 C.F.R. § 429.1"], "do not call": ["47 U.S.C. § 227"], "telemarketers": ["47 U.S.C. § 227", "16 C.F.R. § 310.4"],
    "green card": ["8 U.S.C. § 1255", "8 U.S.C. § 1154"], "deported": ["8 U.S.C. § 1227"], "deportation": ["8 U.S.C. § 1227"],
    "overstayed my visa": ["8 U.S.C. § 1182", "8 U.S.C. § 1202"], "citizenship test": ["8 U.S.C. § 1423"],
    "across the border": ["21 U.S.C. § 952"], "drug smuggling": ["21 U.S.C. § 952", "21 U.S.C. § 960"], "human trafficking": ["18 U.S.C. § 1591"],
    "kidnapping": ["18 U.S.C. § 1201"], "money laundering": ["18 U.S.C. § 1956"], "bank robbery": ["18 U.S.C. § 2113"],
    "copy music": ["17 U.S.C. § 501"], "copyright infringement": ["17 U.S.C. § 501"], "women's sports": ["20 U.S.C. § 1681"],
    "health insurance after": ["29 U.S.C. § 1161"], "cobra": ["29 U.S.C. § 1161"], "pregnant workers": ["42 U.S.C. § 2000gg-1"],
    "fired for being pregnant": ["42 U.S.C. § 2000e-2", "42 U.S.C. § 2000gg-1"], "airline lost my": ["14 C.F.R. § 254.4"],
    "wheelchair ramp": ["42 U.S.C. § 12182", "28 C.F.R. § 36.304"], "bankruptcy": ["11 U.S.C. § 109", "11 U.S.C. § 362"],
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
    whom whose why will with without would you your
    actually advice county current currently didnt doesnt due even friend guy help im isnt issue issues ive next option
    options people person please problem problems question questions really said says situation steps still telling thing
    today told tried trying wanted wants wondering wont yesterday""".split()
)

# "8C-1, Rule 1005": North Carolina keeps its court rules inside one section.
_RULE = re.compile(r"\b(\d+[A-Z]?-\d+),?\s+Rule\s+(\d[\d.]*)\s*$", re.I)

# Words around a section number that name no particular code.
_CITATION_NOISE = frozenset("""section sections sec the of and what is does say statute statutes stat law laws code revised
    annotated compiled general""".split())

_ALIASES = {
    "washington dc": "District of Columbia", "washington d.c.": "District of Columbia", "d.c.": "District of Columbia",
    "dc": "District of Columbia", "nyc": "New York", "new york city": "New York", "ny": "New York",
    "n.y.": "New York", "nj": "New Jersey", "n.j.": "New Jersey",
    "n.c.": "North Carolina", "s.c.": "South Carolina", "n.d.": "North Dakota", "s.d.": "South Dakota",
    "n.h.": "New Hampshire", "n.m.": "New Mexico", "r.i.": "Rhode Island", "w. va.": "West Virginia",
    "calif": "California", "cali": "California",
    "tex": "Texas", "fla": "Florida", "u.s.": "United States", "federal": "United States",
    "californian": "California", "texan": "Texas", "floridian": "Florida", "marylander": "Maryland",
    "new yorker": "New York", "ohioan": "Ohio", "michigander": "Michigan", "virginian": "Virginia",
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
# "charged under penal code 459": a section named in the middle of a story.
_NAMED = re.compile(
    r"((?:[a-z']+\s+){0,3})\b(code|statutes?|§+|sections?|sec\.)\s*(?:§+|sections?|sec\.|number|no\.)?\s*"
    r"([0-9]+[a-z]{0,2}(?:[.:-][0-9]+[a-z]{0,2})*)", re.I)  # words before, kind, number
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


# "Washington County, Oregon" is not in Washington.
_COUNTY = re.compile(r"\bcounty of [a-z]+|\b[a-z]+ county\b", re.I)
_SET_APART = re.compile(r"[\[(]([^\])]+)[\])]")


def _find_jurisdiction(raw: str, names: list[str]) -> tuple[str | None, str]:
    """Returns the jurisdiction the text names, and the text without it."""
    raw = _VETERANS_AFFAIRS.sub("veterans", raw)
    raw = _COUNTY.sub(" ", raw)
    # "[MI] Can I keep my car registered in Illinois": the one set apart is theirs.
    for m in _SET_APART.finditer(raw):
        name, rest = _place_in(m[1], names)
        if name:
            return name, f"{raw[: m.start()]} {rest} {raw[m.end():]}"
    return _place_in(raw, names)


def _place_in(raw: str, names: list[str]) -> tuple[str | None, str]:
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
    if len(plan.citations) <= 2 and (m := _RULE.search(rest)):
        plan.section_number = f"{m[1]}, rule {m[2]}".lower()
    elif len(plan.citations) <= 2 and (found := list(_SECTION.finditer(rest))):
        m = found[-1]
        plan.section_number = (m[1] or m[2]).rstrip(".,:-/").lower()
        plan.section_words = [w for w in words(rest[: m.start()] + " " + rest[m.end():])
                              if w not in _CITATION_NOISE]

    if m := _NAMED.search(rest):
        code = [w for w in words(m[1])[-1:] if m[2].lower() == "code" and w not in _CITATION_NOISE]
        # A bare "section 8" could be any law, or none: it takes the name of
        # the code, or a number only one law in the state would have.
        if code or re.search(r"[.:-]", m[3]):
            plan.named_section = (m[3].lower(), code)

    text = re.sub(r"(?:^|\s)-(\"[^\"]+\"|\w+)", lambda m: (plan.excluded.append(tuple(words(m[1]))), " ")[1], rest)
    for part in re.split(r"\s+OR\s+|\s*\|\s*", text):
        if groups := _groups(part):
            plan.alternatives.append(groups)
    if len(plan.alternatives) == 1 and not plan.excluded and '"' not in rest:
        plan.question = re.sub(r"\s+in$", "", " ".join(rest.split()).rstrip(".?! "), flags=re.I)
    plan.said = f" {' '.join(words(rest))} "
    return plan


_TITLES = {" ".join(words(title)): topic for topic, (_, title, _) in TOPICS.items()}


def landmarks(said: str, place: str | None) -> list[str]:
    """Citations of the well-known laws for what was said, lowercase: the
    main laws of the state when a place is chosen, federal ones when none is.
    The name of a topic, which the search box suggests, gives that topic's laws."""
    name = said.strip()
    if topic := _TITLES.get(name) or _TITLES.get(name.removesuffix(" in")):  # "adoption in Texas"
        if laws := citations_of(topic).get(place or "United States"):
            return [c.lower() for c in laws]
    if place not in (None, "United States"):
        return [c.lower() for c in laws_for(said, place)]
    name = max((n for n in LANDMARKS if f" {n} " in said), key=len, default=None)
    laws = (LANDMARKS[name] if name else []) + laws_for(said, None)
    return [c.lower() for c in dict.fromkeys(laws)]


def in_law(question: str) -> list[str]:
    """What the law calls the everyday words in `question`."""
    said = f" {' '.join(words(question))} "
    return [legal for plain, phrases in PLAIN_TO_LEGAL.items() if f" {plain} " in said for legal in phrases]


def bare(question: str) -> str:
    """`question` without the words that carry no meaning in it."""
    return " ".join(w for w in words(question) if w not in _NOISE)


def compile_tsquery(groups: list[Group], weights: str = "") -> str:
    """Text for to_tsquery(). Words are [a-z0-9'] only, so it cannot be a
    syntax error whatever the person typed."""
    suffix = f":{weights}" if weights else ""

    def phrase(p: Phrase) -> str:
        parts = [f"'{w.replace(chr(39), chr(39) * 2)}'{suffix}" for w in p]
        return "(" + " <-> ".join(parts) + ")"

    return " & ".join("(" + " | ".join(phrase(p) for p in g.phrases) + ")" for g in groups)
