"""The topics a reader can open by name, in plain words, and the main law on
each in every state.

The laws are the ones search already puts first (`main_laws.py`): nothing is
listed here that was not looked up in our own copy. Federal topics, and the
federal law that sets a floor under a state topic, are in `FEDERAL_LAWS`."""

import re

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import CodeNode, Jurisdiction, StatuteVersion
from app.services.in_force import TAIL, TOP, stated_dates
from app.services.main_laws import FEDERAL_FLOOR, STATE_LAWS

# group -> (what readers see, the topic's name in main_laws.json; "" for federal law only)
GROUPS: dict[str, list[tuple[str, str]]] = {
    "Renting a home": [
        ("Security deposits", "security deposit"),
        ("Eviction notices", "eviction notice"),
        ("Repairs a landlord must make", "landlord won't make repairs"),
        ("When a landlord can come in", "landlord entry"),
        ("Rent increases", "rent increase"),
        ("Late rent fees", "late rent fees"),
        ("Breaking a lease early", "breaking a lease early"),
        ("Ending a month-to-month rental", "ending a month to month tenancy"),
        ("Subletting", "subletting"),
        ("Being locked out by a landlord", "changed the locks"),
        ("Harassment by a landlord", "landlord harassment"),
        ("Landlords who punish complaints", "landlord retaliation"),
        ("Things a tenant leaves behind", "belongings left behind by a tenant"),
        ("Renters whose landlord loses the home", "tenants when the landlord is foreclosed"),
        ("Unfair treatment in housing", ""),
    ],
    "Owning a home": [
        ("Foreclosure", "foreclosure"),
        ("Homeowners associations", "homeowners association"),
        ("Neighbors' trees and fences", "neighbor's trees and fences"),
        ("Squatters", "squatters"),
        ("Mobile homes", "mobile homes"),
        ("Home contractors", "home contractors"),
        ("Claims by unpaid contractors", "mechanics liens and unpaid contractors"),
        ("Owning property with someone else", "co-owned property and partition"),
    ],
    "Work and pay": [
        ("Minimum wage", "minimum wage"),
        ("Overtime", "overtime"),
        ("Unpaid wages", "unpaid wages"),
        ("Final paychecks", "final paycheck"),
        ("Money taken out of a paycheck", "wage deductions"),
        ("Pay taken to cover a debt", ""),
        ("Tips", "tips"),
        ("Meal and rest breaks", "meal and rest breaks"),
        ("Sick leave", "sick leave"),
        ("Family and medical leave", ""),
        ("Pregnancy and work", "pregnancy leave"),
        ("Vacation pay", "vacation pay"),
        ("Work expenses", "work expenses"),
        ("Notice of changes to pay or hours", "notice of pay or hours"),
        ("Unfair treatment at work", "job discrimination"),
        ("Disability and work", ""),
        ("Punishment for reporting a problem", "retaliation by employer"),
        ("Unsafe work", "unsafe work"),
        ("Getting hurt at work", "workers compensation"),
        ("Unemployment benefits", "unemployment benefits"),
        ("Noncompete agreements", "noncompete agreement"),
        ("Criminal records and jobs", "criminal record and jobs"),
        ("Blacklisting", "blacklisting"),
        ("Jury duty and jobs", "jury duty and jobs"),
        ("Child labor", "child labor"),
        ("Keeping health insurance after a job ends", ""),
    ],
    "Marriage and divorce": [
        ("Getting married", "getting married"),
        ("Same-sex marriage", "same-sex marriage"),
        ("Prenuptial agreements", "prenuptial agreement"),
        ("Divorce", "divorce"),
        ("How long you must live in a state to divorce", "divorce residency requirement"),
        ("Dividing property in a divorce", "dividing property in a divorce"),
        ("Community and separate property", "community and separate property"),
        ("Alimony", "alimony"),
        ("Cheating by a husband or wife", "suing or being cheated on by a spouse"),
        ("Changing your name", "changing your name"),
    ],
    "Children and parents": [
        ("Child custody", "child custody"),
        ("Changing a custody order", "changing a custody order"),
        ("Child support", "child support"),
        ("Changing child support", "changing child support"),
        ("Paying for a child's college", "paying for a child's college"),
        ("Who is the legal father", "paternity"),
        ("Moving away with a child", "moving away with a child"),
        ("Taking a child without permission", "taking a child without permission"),
        ("Grandparents' rights", "grandparents' rights"),
        ("Adoption", "adoption"),
        ("Ending parental rights", "ending parental rights"),
        ("Guardianship", "guardianship"),
        ("Leaving home before 18", "emancipation"),
        ("Child abuse", "child abuse"),
        ("Leaving a child alone in a car", "leaving a child alone in a car"),
    ],
    "School": [
        ("Skipping or leaving school", "dropping out or skipping school"),
        ("Homeschooling", "homeschooling"),
        ("Bullying at school", "bullying at school"),
        ("School vaccines", "school vaccines"),
        ("Unfair treatment by sex at school", ""),
        ("Student records", ""),
    ],
    "Police, arrests and court": [
        ("Police searches", ""),
        ("Seeing a judge after an arrest", "how soon you see a judge after arrest"),
        ("Warrants and missed court dates", "warrants and missed court dates"),
        ("Pulling over for police", "pulling over for police"),
        ("Resisting arrest", "resisting arrest"),
        ("False police reports", "false police reports"),
        ("Recording phone calls", "recording phone calls"),
        ("Property taken by police", ""),
        ("Breaking probation rules", "probation violations"),
        ("Clearing a criminal record", "expungement"),
        ("Small claims court", "small claims court"),
        ("Time limits to sue over an injury", "statute of limitations personal injury"),
        ("Time limits to sue over a contract", "time limit to sue on a contract"),
    ],
    "Safety and violence": [
        ("Protective orders", "protective order"),
        ("Breaking a protective order", "violating a protective order"),
        ("Harassment and stalking", "harassment or stalking"),
        ("Threats", "criminal threats"),
        ("Assault and battery", "assault or battery"),
        ("Self-defense", "self defense"),
        ("Shooting an intruder", "shooting an intruder"),
        ("Carrying a hidden gun", "carrying a concealed gun"),
        ("Guns and people with felonies", "felon with a gun"),
        ("Age of consent", "age of consent"),
        ("Nude photos shared without consent", "nude photos shared"),
        ("Indecent exposure", "indecent exposure"),
        ("Sex offender registration", "sex offender registration"),
        ("Elder abuse", "elder abuse"),
    ],
    "Other crimes": [
        ("Theft", "theft"),
        ("Shoplifting", "shoplifting"),
        ("Burglary", "burglary"),
        ("Trespassing", "trespassing"),
        ("Vandalism", "vandalism"),
        ("Identity theft", "identity theft"),
        ("Stolen or opened mail", ""),
        ("Food stamp fraud", "food stamp fraud"),
        ("Marijuana", "marijuana"),
        ("Having illegal drugs", "drug possession"),
        ("Underage drinking", "underage drinking"),
        ("Fake IDs", "fake id"),
        ("Noise and disorderly conduct", "disorderly conduct and noise"),
    ],
    "Driving and cars": [
        ("Drunk driving", "dui"),
        ("Speeding", "speeding"),
        ("Reckless or careless driving", "reckless or careless driving"),
        ("Street racing", "street racing"),
        ("Driving without a license", "driving without a license"),
        ("Driving on a suspended license", "driving on a suspended license"),
        ("Tickets and license points", "licence points and tickets"),
        ("Red lights and stop signs", "red light or stop sign"),
        ("Yielding and people on foot", "failing to yield and pedestrians"),
        ("Stopped school buses", "passing a stopped school bus"),
        ("Texting while driving", "texting while driving"),
        ("Seat belts", "seat belt"),
        ("Child car seats", "child car seat"),
        ("Car accidents", "car accidents"),
        ("Leaving the scene of a crash", "hit and run"),
        ("Car insurance", "car insurance"),
        ("Car registration", "car registration"),
        ("Vehicle inspection", "vehicle inspection"),
        ("Towing", "towing"),
        ("Loud exhausts", "loud exhaust"),
        ("Lemon laws for bad cars", "lemon law"),
        ("Buying or selling a used car", "selling or buying a used car privately"),
        ("Titles for salvaged or abandoned cars", "title for a salvage or abandoned vehicle"),
    ],
    "Money, shopping and business": [
        ("Debt collectors", "harassment by debt collectors under state law"),
        ("Credit reports", ""),
        ("Bankruptcy", ""),
        ("Unwanted sales calls", ""),
        ("Unfair or dishonest sales", "unfair or deceptive sales"),
        ("Refunds and returns", "self checkout refund and returns"),
        ("Gym contracts", "gym and health club contracts"),
        ("Spoken and written contracts", "verbal contracts"),
        ("Lies that hurt your name", "defamation"),
        ("Starting an LLC", "llc"),
        ("Business licenses", "business licence"),
        ("Copyright", ""),
        ("Trademarks", ""),
        ("Patents", ""),
    ],
    "Wills and family property": [
        ("Making a will", "making a will"),
        ("Dying without a will", "dying without a will"),
        ("Getting a copy of a will", "getting a copy of a will"),
        ("Small estates", "small estate"),
        ("Debts after someone dies", "debts after someone dies"),
        ("Trustees who won't show the records", "trustees who won't give an account"),
        ("Power of attorney", "power of attorney"),
    ],
    "Voting": [
        ("Who can vote", "who can vote"),
        ("Voter ID", "voter id"),
        ("Voting by mail", "voting by mail"),
        ("Voting after a felony", "voting after a felony"),
        ("Unfair treatment in voting", ""),
    ],
    "Health and identity": [
        ("Abortion", "abortion"),
        ("Gender transition care for minors", "gender transition care for minors"),
        ("Changing the sex on a birth certificate", "changing the sex on a birth certificate"),
        ("Emergency room care", ""),
        ("Privacy of medical records", ""),
    ],
    "Animals": [
        ("Service and support animals", "emotional support and service animals"),
        ("Dog bites", "dog bite"),
        ("Animal cruelty", "animal cruelty"),
        ("Hunting", "hunting"),
    ],
    "Immigration and military": [
        ("Becoming a citizen", ""),
        ("Green cards", ""),
        ("Deportation", ""),
        ("Military members and leases", ""),
        ("Loans to military members", ""),
    ],
}

# Not a topic of its own: search uses it to tell New York City's court apart.
FOLDED = {"city small claims": "small claims court"}

# By the name readers see.
FEDERAL_LAWS: dict[str, list[str]] = {
    "Same-sex marriage": ["28 U.S.C. § 1738C", "1 U.S.C. § 7", "U.S. Const. amend. XIV"],
    "Who can vote": ["52 U.S.C. § 20507", "52 U.S.C. § 21083"],
    "Voting by mail": ["52 U.S.C. § 20302"],
    "Unfair treatment in voting": ["52 U.S.C. § 10301"],
    "Unfair treatment in housing": ["42 U.S.C. § 3604"],
    "Pay taken to cover a debt": ["15 U.S.C. § 1673"],
    "Family and medical leave": ["29 U.S.C. § 2612"],
    "Disability and work": ["42 U.S.C. § 12112"],
    "Keeping health insurance after a job ends": ["29 U.S.C. § 1161"],
    "Unfair treatment by sex at school": ["20 U.S.C. § 1681"],
    "Student records": ["20 U.S.C. § 1232g"],
    "Police searches": ["U.S. Const. amend. IV"],
    "Recording phone calls": ["18 U.S.C. § 2511"],
    "Property taken by police": ["18 U.S.C. § 981", "21 U.S.C. § 881"],
    "Stolen or opened mail": ["18 U.S.C. § 1708", "18 U.S.C. § 1702"],
    "Debt collectors": ["15 U.S.C. § 1692d", "15 U.S.C. § 1692c"],
    "Credit reports": ["15 U.S.C. § 1681i", "15 U.S.C. § 1681b"],
    "Bankruptcy": ["11 U.S.C. § 109", "11 U.S.C. § 362"],
    "Unwanted sales calls": ["47 U.S.C. § 227"],
    "Copyright": ["17 U.S.C. § 102", "17 U.S.C. § 408", "17 U.S.C. § 501"],
    "Trademarks": ["15 U.S.C. § 1051", "15 U.S.C. § 1114"],
    "Patents": ["35 U.S.C. § 101", "35 U.S.C. § 271"],
    "Emergency room care": ["42 U.S.C. § 1395dd"],
    "Privacy of medical records": ["45 C.F.R. § 164.502", "45 C.F.R. § 164.524"],
    "Becoming a citizen": ["8 U.S.C. § 1427"],
    "Green cards": ["8 U.S.C. § 1255", "8 U.S.C. § 1154"],
    "Deportation": ["8 U.S.C. § 1227"],
    "Military members and leases": ["50 U.S.C. § 3955"],
    "Loans to military members": ["10 U.S.C. § 987"],
}

# Said above the laws, where the code alone would mislead. Checked 2026-12-26.
NOTES: dict[str, str] = {
    "Abortion": (
        "Courts have stopped some abortion laws that states still print in their codes. We left out the ones we know "
        "were stopped, but this can change fast. Check what applies in your state today before you act."
    ),
    "Same-sex marriage": (
        "In 2015 the U.S. Supreme Court ruled in Obergefell v. Hodges that every state must let same-sex couples "
        "marry. Some states still print older bans in their codes. They cannot enforce them."
    ),
    "Gender transition care for minors": (
        "Courts have stopped some of these laws and allowed others, and cases are still open. We left out the ones we "
        "know were stopped. Check what applies in your state today before you act."
    ),
}


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower().replace("'", "")).strip("-")


TOPICS: dict[str, tuple[str, str, str]] = {
    slug(title): (group, title, name) for group, topics in GROUPS.items() for title, name in topics
}


def citations_of(topic: str) -> dict[str, list[str]]:
    """Place -> the main laws on the topic, the main one first."""
    _, title, name = TOPICS[topic]
    laws = {place: list(cited) for place, cited in STATE_LAWS.get(name, {}).items()}
    for part, whole in FOLDED.items():
        if whole == name:
            for place, cited in STATE_LAWS[part].items():
                laws[place] = list(dict.fromkeys(laws.get(place, []) + cited))
    federal = FEDERAL_LAWS.get(title) or FEDERAL_FLOOR.get(name)
    return {"United States": federal, **laws} if federal else laws


def laws_on(db: Session, topic: str) -> list[dict]:
    """The topic's laws that we hold, by place, federal first. Where a number
    stands on two sections, the one in force today."""
    wanted = citations_of(topic)
    rows = (
        db.query(CodeNode, Jurisdiction.name, func.left(StatuteVersion.raw_text, TOP), func.right(StatuteVersion.raw_text, TAIL))
        .join(StatuteVersion, StatuteVersion.code_node_id == CodeNode.id)
        .join(Jurisdiction, Jurisdiction.id == CodeNode.jurisdiction_id)
        .filter(
            func.lower(CodeNode.citation).collate("C").in_({c.lower() for cited in wanted.values() for c in cited}),
            StatuteVersion.end_date.is_(None),
        )
        .order_by(CodeNode.sort_order)
    )
    held: dict[tuple[str, str], tuple[bool, CodeNode]] = {}
    for node, place, top, tail in rows:
        now = stated_dates(node.heading, f"{top}\n{tail}").in_force
        key = (place, node.citation.lower())
        if key not in held or now and not held[key][0]:
            held[key] = (now, node)
    places = []
    for place, cited in wanted.items():
        laws = [held[key][1] for c in cited if (key := (place, c.lower())) in held]
        if laws:
            places.append({"place": place, "laws": laws})
    return places
