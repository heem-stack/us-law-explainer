"""Two lists written by hand, so that no model has to guess what a legal term means.

EVERYDAY: terms with a short everyday phrase that means the same. The model gets
the ones in the part of the law it is rewriting.
DEFINED: terms that stay in a summary because no short phrase is exact. The model
is told to leave them alone, and code adds their meaning under the summary. The
words around a term can rule it out: "in the judgment of the company" is not a
court's judgment, and an "estate or interest" in land is not what a person leaves.

To add a term, put the longer phrase above the shorter one it contains."""

import re

EVERYDAY = [
    (r"remov(?:ing|al of) the disabilities of minority(?: of the applicant)?(?: for general purposes)?", "treating the person as an adult for general legal purposes"),
    (r"dissolution of (?:the |a |their )?marriage", "divorce"),
    (r"(?:not )?subject to collateral attack", "(cannot) be challenged later in a separate case"),
    (r"decree", "final court order"),
    (r"insupportable", "unbearable"),
    (r"legitimate ends of the marital relationship", "proper purposes of the marriage"),
    (r"finally convicted", "found guilty, with no appeal left"),
    (r"commenced? and prosecuted?", "started (the lawsuit)"),
    (r"(?:bring|maintain|commence|institute)(?:s|d|ing)? (?:a |an |any )?(?:civil )?(?:suit|action)|(?:suit|action) (?:is|was|be) (?:brought|commenced)", "start a lawsuit"),
    (r"cause of action accrues", "right to sue begins"),
    (r"court of competent jurisdiction", "court with power to hear the case"),
    (r"prevailing party", "side that wins"),
    (r"attorney['’]?s?['’]? fees", "lawyer's fees"),
    (r"surrenders? (?:possession of )?(?:of )?the premises|vacates? the premises", "moves out"),
    (r"holds? over without", "stays after the rental time ends without"),
    (r"premises", "property"),
    (r"dwelling unit|dwelling", "home"),
    # everyday_wording swaps in "tenant" and "landlord" only where the lease is of property.
    (r"lessee", "person or business leasing"),
    (r"lessor", "owner leasing it out"),
    (r"notwithstanding|irrespective of", "even if ... says otherwise / regardless of"),
    (r"pursuant to", "under"),
    (r"in accordance with", "as required by / following / according to"),
    (r"immune from (?:any )?civil liability", "cannot be made to pay money in a lawsuit"),
    (r"immune from criminal prosecution", "cannot be charged with a crime"),
    (r"liable (?:to|for)|liable", "legally responsible"),
    (r"actual damages", "money for real losses"),
    (r"per ?centum", "percent"),
    (r"aggregate", "total"),
    (r"decedent", "person who died"),
    (r"intestate", "without a will"),
    (r"testator", "person who makes the will"),
    (r"surviving spouse", "husband or wife who is still living"),
    (r"petit juror", "trial juror"),
    (r"reconstituted", "made again"),
    (r"fictitious", "made-up"),
    (r"willful(?:ly)?|wilful(?:ly)?", "on purpose (willfully)"),
    (r"in reckless disregard (?:to|of)", "knowing of a serious risk of ... and ignoring it (recklessly)"),
    (r"rebuttable presumption|(?:rebuttably )?presumed", "assumed, unless someone proves otherwise"),
    (r"conclusively presumed", "assumed, and no one can prove otherwise"),
    (r"preponderance of the evidence", "proof that it is more likely true than not"),
    (r"clear and convincing evidence", "strong proof (clear and convincing evidence)"),
    (r"larceny", "stealing (larceny)"),
    (r"chattels", "belongings"),
    (r"real property|real estate", "land and buildings"),
    (r"imminent commission of", "committing, when it is about to happen,"),
    (r"imminent", "about to happen"),
    (r"arrears|arrearage", "unpaid amounts"),
    (r"fit for human habitation", "safe and fit to live in"),
    (r"untenantable", "not fit to live in"),
    (r"null and void|void", "has no legal effect"),
    (r"in lieu of", "instead of"),
    (r"heretofore", "before now"),
    (r"hereinafter", "from here on"),
    (r"hereby|thereof|therein|thereto|thereunder|herein|hereunder|hereof|therefor|whereby|wherein", "(leave out, or say what it points to)"),
    (r"promulgate[sd]?", "officially issue"),
    (r"adjudged|adjudicat(?:ed|e)", "decided by a court"),
    (r"necessaries", "basic needs"),
    (r"workm[ae]n", "workers"),
    (r"a sum sufficient for", "enough money for"),
    (r"bona fide", "real and honest (bona fide)"),
    (r"egress", "way out"),
    (r"ingress", "way in"),
    (r"conspicuous(?:ly)?", "easy to notice"),
    (r"remuneration", "pay"),
    (r"gratuity", "tip"),
    (r"utilize", "use"),
    (r"commence[sd]?(?:ment)?", "start"),
    (r"terminat(?:e|es|ed|ion|ing)", "end"),
    (r"cease", "stop"),
    (r"prior to", "before"),
    (r"subsequent to", "after"),
    (r"expiration", "end"),
    (r"furnish(?:es|ed)?", "give"),
    (r"procure", "get"),
    (r"impracticable", "not practical"),
    (r"forthwith", "right away"),
    (r"desertion", "leaving a spouse without good reason (desertion)"),
    (r"justified in using", "allowed by law to use"),
    (r"deadly physical force|deadly force", "deadly force"),
    (r"any degree of", "any amount of"),
    (r"indebtedness", "debt"),
    (r"aforesaid|aforementioned|said(?= \w+ (?:shall|is|may))", "the / that"),
    (r"secretes", "hides"),
    (r"accrued", "built up"),
    (r"duly", "properly"),
    (r"deemed", "treated as"),
    (r"moneys|monies", "money"),
    (r"in excess of", "more than"),
    (r"provided,? (?:however,? )?that", "but only if / but"),
    (r"expend(?:ed|iture|itures)?", "spend / spending"),
    (r"disburse(?:d|ment)?", "pay out"),
]

DEFINED = [
    ("statute of limitations", r"statutes? of limitations?", "the time limit for starting a lawsuit or criminal case"),
    ("jurisdiction", r"jurisdictions?", "the area or the kinds of cases a court or government has power over"),
    ("testamentary capacity", r"testamentary capacity", "being able to understand what making a will means"),
    ("plenary guardian", r"plenary guardian", "a guardian with full power over a person's affairs"),
    ("judgment", r"(?<!in the )(?<!in its )(?<!in his )(?<!in her )(?<!in their )(?<!business )(?<!professional )(?:judgments?|judgements?)", "a court's final decision"),
    ("domicile", r"domicil\w+", "the place a person treats as their permanent home"),
    ("breach", r"breach(?:es|ed)?", "breaking an agreement or a duty"),
    ("codefendant", r"codefendants?", "another person accused or sued in the same case"),
    ("statutory", r"statut(?:e|es|ory)(?! of limit)", "written law passed by lawmakers"),
    ("due process", r"due process", "fair legal steps, such as notice and a hearing"),
    ("administrative hearing", r"administrative (?:hearing|procedure(?! act)|review)", "a hearing or review run by a government agency instead of a court"),
    ("subrogation", r"subrogat\w+", "taking over someone's right to collect money after paying them"),
    ("in kind", r"in[- ]kind", "in goods or services instead of money"),
    ("escrow", r"escrow", "money held by a third person until a condition is met"),
    ("allegation", r"alleg(?:ation|ations|ed|es)", "a claim that has not been proved yet"),
    ("aggrieved", r"aggrieved", "harmed by a decision or act"),
    ("petition", r"petitions?", "a written request to a court or agency"),
    ("collateral attack", r"collateral attack", "challenging a court order in a separate case instead of appealing it"),
    ("petitioner", r"petitioners?", "the person who asks the court for something"),
    ("respondent", r"respondents?", "the person on the other side of the court case"),
    ("plaintiff", r"plaintiffs?", "the person who starts a lawsuit"),
    ("defendant", r"defendants?", "the person who is sued or charged with a crime"),
    ("annulment", r"annulments?|annulled|nullity", "a court ruling that a marriage was never valid"),
    ("deferred adjudication", r"deferred adjudication", "a judge puts off a finding of guilt while the person follows set rules"),
    ("tenancy", r"tenancy", "the arrangement or time in which a tenant rents a place"),
    ("ejectment", r"ejectment", "a lawsuit to get land or a building back"),
    ("punitive damages", r"punitive damages|exemplary damages", "extra money meant to punish, on top of the real losses"),
    ("damages", r"damages(?! and charges)", "money a court orders someone to pay for a loss or injury"),
    ("creditor", r"creditors?", "someone who is owed money"),
    ("debtor", r"debtors?", "someone who owes money"),
    ("trustee in bankruptcy", r"trustee in bankruptcy|bankruptcy trustee", "the person who handles a bankrupt person's property"),
    ("garnishment", r"garnish(?:ment|ed|ee)?", "taking part of someone's pay, or money held for them, to cover a debt"),
    ("disposable earnings", r"disposable earnings", "pay left after the deductions the law requires"),
    ("bequest", r"bequests?|bequeath\w*|devise[sed]*", "property left to someone in a will"),
    ("descendants", r"descendants?", "children, grandchildren, great-grandchildren and so on"),
    ("executor or personal representative", r"executors?|personal representatives?", "the person in charge of settling the affairs of someone who died"),
    ("estate", r"(?<!real )(?<!life )estate(?! or interest| in (?:land|property|real))", "what a person owns and owes"),
    ("probate", r"probate", "the court process for a will"),
    ("codicil", r"codicils?", "a change or addition to a will"),
    ("fiduciary", r"fiduciar(?:y|ies)", "a person who must act for someone else's benefit"),
    ("material", r"material(?:ly)?(?= fact| false|ly false| misrep| omission| breach)|materially", "important enough to matter"),
    ("fraudulent", r"fraudulent(?:ly)?|defraud", "meant to cheat someone"),
    ("reckless", r"reckless(?:ly)?", "knowing of a serious risk and ignoring it"),
    ("malice", r"malice|malicious(?:ly)?", "meaning to do harm"),
    ("negligence", r"negligen(?:ce|t|tly)", "not being as careful as the law requires"),
    ("prima facie evidence", r"prima facie(?: evidence)?", "enough proof unless someone shows otherwise"),
    ("affirmative defense", r"affirmative defense", "a defense the accused person or the person being sued has to raise and prove"),
    ("burden of proof", r"burden of proof", "the duty to prove something"),
    ("misdemeanor", r"misdemeanors?", "a crime less serious than a felony"),
    ("felony", r"felon(?:y|ies)", "a serious crime"),
    ("summary offense", r"summary offense", "a minor crime"),
    ("infraction", r"infractions?", "a minor violation"),
    ("arson", r"arson", "setting fire to property on purpose, against the law"),
    ("robbery", r"robbery", "taking something from a person by force or threat"),
    ("extortion", r"extort(?:ion|ed)?", "getting something by threats"),
    ("personal property", r"personal property", "things a person owns that are not land or buildings"),
    ("trespass", r"trespass(?:es|ing|er)?", "going onto or harming someone's property without the right to"),
    ("forcible entry", r"forcible entry", "taking over property by force, without a court order"),
    ("detainer", r"(?:forcible |unlawful )?detainer", "staying on property without the right to"),
    ("writ of possession", r"writ of possession", "a court order to give a property back"),
    ("levy", r"lev(?:y|ied)", "an official order to collect money or take property"),
    ("affidavit", r"affidavits?", "a written statement the person swears is true"),
    ("subpoena", r"subpoenas?", "an order to come to court or bring documents"),
    ("summons", r"summons", "an official notice of a court case"),
    ("ex parte", r"ex parte", "with only one side present"),
    ("injunction", r"injunct(?:ion|ions|ive relief)|enjoin(?:ed)?", "a court order to do or stop doing something"),
    ("alimony", r"alimony|spousal support", "payments to support a husband, wife or former spouse"),
    ("guardian", r"guardians?", "a person with the legal duty to care for someone else"),
    ("conservator", r"conservators?", "a person a court puts in charge of someone else's money or care"),
    ("guardian ad litem", r"guardian ad litem", "a person the court picks to speak for a child or a person who needs help"),
    ("minor", r"minors?(?= child| under| who| to| or| is| may| from| for|['’]|[.,;])", "a person under the legal adult age"),
    ("emancipated", r"emancipated", "legally treated as an adult"),
    ("mitigate", r"mitigate|mitigation", "make a loss smaller"),
    ("indemnify", r"indemnif(?:y|ied|ies|ication)", "pay back, or protect from, a loss"),
    ("surety", r"suret(?:y|ies)", "someone who promises to pay if another person does not"),
    ("bond", r"(?:surety )?bond(?! (?:or|issues?|anticipation)\b)", "a written promise to pay, often a set amount if a duty is not met"),
    ("lien", r"liens?", "a legal claim on property until a debt is paid"),
    ("encumbrance", r"encumbrances?|encumbered", "a debt or claim attached to property"),
    ("mortgagee", r"mortgagees?", "the lender on a mortgage"),
    ("mortgagor", r"mortgagors?", "the borrower on a mortgage"),
    ("foreclosure", r"foreclos(?:ure|e|ed)", "taking and selling a property over an unpaid loan"),
    ("per stirpes", r"per stirpes", "divided by family branch"),
    ("probable cause", r"probable cause", "good reason, based on facts, to believe something"),
    ("probation", r"probation", "a sentence served outside jail, with rules"),
    ("parole", r"parole", "early release from prison, with rules"),
    ("restitution", r"restitution", "paying back someone for a loss"),
    ("expunge", r"expunge(?:d|ment)?", "erase from a record"),
    ("habeas corpus", r"habeas corpus", "a court check on whether someone is being held lawfully"),
    ("security interest", r"security interests?", "a lender's claim on property that backs up a debt"),
    ("secured party", r"secured part(?:y|ies)", "a lender or seller with a claim on the property"),
    ("perfected", r"perfect(?:ed|ion)", "made official, so that the claim counts against other people"),
    ("ordinance", r"ordinances?", "a city or county law"),
    ("political subdivision", r"political subdivisions?", "a city, county, district or other local government"),
    ("solemnize", r"solemniz(?:e|ed|es|ation|ing)", "perform (a wedding)"),
    ("rescission", r"rescissions?|rescind(?:ed|s)?", "canceling an agreement as if it had never been made"),
    ("fiscal year", r"fiscal year", "a budget year, which may not match the calendar year"),
    ("de novo", r"de novo", "from the start, as if new"),
    ("adultery", r"adultery", "sex between a married person and someone who is not their spouse"),
    ("common law", r"common law", "law made by court decisions"),
    ("good faith", r"good[- ]faith", "honestly"),
    ("abandoned", r"abandon(?:ed|ment)(?= the (?:premises|property))", "left for good"),
    ("remand", r"remand(?:ed)?", "sent back"),
    ("adjudication", r"adjudicat(?:ion|ory)", "a court's or agency's official decision"),
]

# Words a finished rewrite should no longer have.
_LEGALESE = re.compile(
    r"\b(?:dissolution of marriage|pursuant to|notwithstanding|thereof|therein|thereto|hereby|herein|"
    r"heretofore|commence[sd]?|dwelling unit|court of competent jurisdiction|prevailing party|"
    r"per centum|decedent|intestate|cause of action|in accordance with|prior to|subsequent to|"
    r"in lieu of|forthwith|chattels|appurtenan\w+|aforesaid|"
    r"said (?:person|property|court|city|county)|such (?!as\b)\w+)\b",
    re.I)

_everyday = [(re.compile(rf"\b(?:{pattern})\b", re.I), phrase) for pattern, phrase in EVERYDAY]
_defined = [(term, re.compile(rf"\b(?:{pattern})\b", re.I), meaning) for term, pattern, meaning in DEFINED]


_LEASE_OF_PROPERTY = re.compile(
    r"\b(?:premises|dwellings?|apartments?|buildings?|lands?|real (?:property|estate)|residential"
    r"|tenants?|landlords?|housing|homes?)\b",
    re.IGNORECASE,
)
_IF_PROPERTY = {
    "person or business leasing": "tenant",
    "owner leasing it out": "landlord",
}


def everyday_wording(part: str) -> list[tuple[str, str]]:
    """(words in the law, what to write instead)"""
    of_property = bool(_LEASE_OF_PROPERTY.search(part))
    found: list[tuple[str, str]] = []
    taken: list[range] = []
    for pattern, phrase in _everyday:
        for match in pattern.finditer(part):
            if any(match.start() in span for span in taken):
                continue
            taken.append(range(*match.span()))
            if of_property:
                phrase = _IF_PROPERTY.get(phrase, phrase)
            if phrase not in (p for _, p in found):
                found.append((match[0].strip(), phrase))
    return found


def terms_to_keep(part: str) -> list[str]:
    return [term for term, pattern, _ in _defined if pattern.search(part)]


def words_to_know(summary: str) -> list[tuple[str, str]]:
    """(term, meaning) for each defined term a finished summary uses."""
    return [(term, meaning) for term, pattern, meaning in _defined if pattern.search(summary)]


def legalese(rewrite: str) -> list[str]:
    return sorted({match[0].lower() for match in _LEGALESE.finditer(rewrite)})
