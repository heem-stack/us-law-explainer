"""Asks the search everyday questions whose answer is a known law, and reports
how often that law is in the first results and how long each search took.

    API_DATABASE_URL=... python scripts/check_search.py

Needs the full set of laws loaded. The citations were picked by hand. The
search has been tuned on these questions, so expect new ones to do worse; add
one whenever a search disappoints someone."""

import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import SessionLocal  # noqa: E402
from app.services.search import hybrid_search  # noqa: E402

QUESTIONS = [
    ("can my landlord kick me out in Texas", r"Tex\. Prop\. Code § (24\.|92\.)"),
    ("security deposit return California", r"Civ\. Code § 1950\.5"),
    ("how much notice before rent increase Oregon", r"§ 90\.(323|600)"),
    ("drunk driving penalties Ohio", r"§ 4511\.19$"),
    ("dui Florida", r"§ 316\.193$"),
    ("is weed legal in Colorado", r"§ (18-18-4(06|34)|44-10-)"),
    ("can I carry a gun in Georgia", r"§ 16-11-12[5-9]"),
    ("shoplifting Illinois", r"5/16-25$"),
    ("child support Michigan", r"§ (552\.(451|452|454|6\d\d|5\d\d|15)|722\.(3|717|27))"),
    ("child custody New York", r"(Dom\. Rel\. Law § (70|75|76|240)|Fam\. Ct\. Act § (65|44))"),
    ("what happens if someone dies without a will in Virginia", r"§ 64\.2-20[0-3]"),
    ("minimum wage Washington", r"§ 49\.46\."),
    ("final paycheck after being fired California", r"Lab\. Code § 20[1-3]"),
    ("record a phone call without permission Pennsylvania", r"18 Pa\. C\.S\. § 57(03|04|25)"),
    ("restraining order New Jersey", r"§ 2C:(25-(2[89]|34)|14-1[4-6])"),
    ("statute of limitations personal injury Arizona", r"§ 12-542$"),
    ("expunge criminal record Indiana", r"§ 35-38-9-"),
    ("lemon law Massachusetts", r"ch\. 90, § 7N"),
    ("dog bite Minnesota", r"§ 347\.(22|5)"),
    ("homeschool Tennessee", r"§ 49-6-3050"),
    ("squatters rights Nevada", r"§ (11\.1[1-5]0|40\.09|205\.081)"),
    ("self defense Kentucky", r"503\.0[5-7]\d"),
    ("identity theft North Carolina", r"§ 14-113\.20"),
    ("texting while driving Utah", r"§ 41-6a-1716"),
    ("how to vote by mail in Wisconsin", r"§ 6\.(20|8[5-8])"),
    ("speeding ticket Alabama", r"§ 32-5A-17"),
    ("hoa fees Florida", r"§ 720\.30"),
    ("power of attorney Texas", r"Est\. Code § 75[12]\."),
    ("eviction notice Maryland", r"Real Prop\. § 8-40"),
    ("divorce waiting period Kansas", r"23-27"),
    ("overtime pay", r"29 U\.S\.C\. § 207"),
    ("lying to the FBI", r"18 U\.S\.C\. § 1001$"),
    ("family medical leave", r"29 U\.S\.C\. § 26\d\d"),
    ("service dog in restaurants", r"(42 U\.S\.C\. § 12182|28 C\.F\.R\. § 36\.302)"),
    ("debt collector harassment", r"15 U\.S\.C\. § 1692"),
    ("workplace discrimination because of race", r"42 U\.S\.C\. § 2000e"),
    ("free speech", r"amend\. I$"),
    ("right to remain silent", r"amend\. V$"),
    ("can police search my car", r"amend\. IV$"),
    ("Ohio 2903.01", r"§ 2903\.01$"),
    ("18 USC 1001", r"18 U\.S\.C\. § 1001$"),
    ("California Penal Code 187", r"Penal Code § 187$"),
    ("NY Penal Law 125.25", r"Penal Law § 125\.25$"),
    ("29 cfr 1910.134", r"29 C\.F\.R\. § 1910\.134$"),
    ("KRS 507.020", r"507\.020$"),
    ("second amendment", r"amend\. II$"),
    ("fed. r. civ. p. 12", r"Civ\. P\. 12$"),
    ("florida statutes 790.06", r"§ 790\.06$"),
    ("texas shoplifting penalties", r"Penal Code § 31\.03$"),
    ("can I record a conversation in California", r"Penal Code § 63[2-7]"),
    ("security deposit New York", r"Gen\. Oblig\. Law § 7-10[3-8]"),
    ("dui penalties Arizona", r"§ 28-138[1-7]"),
    ("legal age to buy cigarettes in Ohio", r"§ 2927\.02"),
    ("murder Michigan", r"§ 750\.31[67]"),
    ("lemon law New Jersey", r"§ 56:12-(29|3\d|4\d)"),
    ("grounds for divorce Virginia", r"§ 20-91"),
    ("speed limit school zone Texas", r"Transp\. Code § 54[1-5]\."),
    ("open container Washington", r"§ 46\.61\.519"),
    ("hit and run Florida", r"§ 316\.0(27|61|63)"),
    ("trespassing Colorado", r"§ 18-4-50[2-4]"),
    ("workers comp Illinois", r"820 ILCS 305"),
    ("dog bite California", r"Civ\. Code § 3342"),
    ("concealed carry permit Tennessee", r"§ 39-17-13(51|66)"),
    ("stalking Minnesota", r"§ 609\.749"),
    ("how do I change my name in Georgia", r"§ 19-12-1"),
    ("landlord enter apartment without notice Arizona", r"§ 33-1343"),
    ("tenant repair and deduct Oregon", r"§ 90\.36[058]"),
    ("kidnapping", r"18 U\.S\.C\. § 1201"),
    ("robocalls", r"47 U\.S\.C\. § 227"),
    ("bank robbery", r"18 U\.S\.C\. § 2113"),
    ("tax evasion", r"26 U\.S\.C\. § 7201"),
    ("mail fraud", r"18 U\.S\.C\. § 1341"),
    ("social security disability benefits", r"42 U\.S\.C\. § 423"),
    ("car theft California", r"Veh\. Code § 10851|Penal Code § 487"),
    ("how old to get married in Texas", r"Fam\. Code § 2\.(003|009|10\d)"),
    ("paid sick leave Arizona", r"§ 23-37[1-5]"),
    ("graffiti Nevada", r"§ 206\.(33|125|34)"),
    ("public intoxication Indiana", r"§ 7\.1-5-1-3"),
    ("bad check Florida", r"§ 832\.0|§ 68\.065"),
    ("cyberbullying Louisiana", r"14:40\.7"),
    ("child car seat Illinois", r"625 ILCS 25|5/12-603"),
    ("landlord retaliation Virginia", r"§ 55\.1-1258"),
    ("adoption consent Ohio", r"§ 3107\.0"),
    ("prenuptial agreement Texas", r"Fam\. Code § 4\.00"),
    ("resisting arrest New York", r"§ 205\.30"),
    ("noncompete agreement Colorado", r"§ 8-2-113"),
    ("elder abuse Oregon", r"§ 124\."),
    ("counterfeit money", r"18 U\.S\.C\. § 47[1-3]"),
    ("perjury", r"18 U\.S\.C\. § 162[1-3]"),
    ("whistleblower protection federal employees", r"5 U\.S\.C\. § (2302|1213|1214|1221)"),
    ("can a debt collector call my job", r"15 U\.S\.C\. § 1692"),
    ("right to vote for women", r"amend\. XIX"),
    ("military draft registration", r"50 U\.S\.C\. § 380"),
]


def main() -> None:
    db = SessionLocal()
    ranks, times = [], []
    for question, answer in QUESTIONS:
        start = time.perf_counter()
        results = hybrid_search(db, question, limit=10)
        times.append(time.perf_counter() - start)
        rank = next((i for i, r in enumerate(results, 1) if re.search(answer, r["citation"])), None)
        ranks.append(rank)
        first = f"   (first: {results[0]['citation']} {(results[0]['heading'] or '')[:45]})" if rank != 1 and results else ""
        print(f"{rank or 'no':>3}  {times[-1]:5.2f}s  {question}{first}")
    times.sort()
    print(f"\n{len(QUESTIONS)} questions. Right law first: {sum(r == 1 for r in ranks)}; in the first 3: "
          f"{sum(bool(r) and r <= 3 for r in ranks)}; in the first 10: {sum(bool(r) for r in ranks)}.")
    print(f"Time: median {times[len(times) // 2]:.2f}s, slowest tenth over {times[int(len(times) * 0.9)]:.2f}s.")


if __name__ == "__main__":
    main()
