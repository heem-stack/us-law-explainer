"""Asks the search everyday questions whose answer is a known law, and reports
how often that law is in the first results and how long each search took.

    API_DATABASE_URL=... python scripts/check_search.py

Needs the full set of laws loaded and `build_meaning.py` run. The citations were
picked by hand. Add a question whenever a search disappoints someone."""

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import SessionLocal  # noqa: E402
from app.services.main_laws import STATE_LAWS  # noqa: E402
from app.services.search import hybrid_search  # noqa: E402
from app.services.spelling import mend  # noqa: E402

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

# Written in the words people use. The meaning weight was chosen on the first 40
# and the last 40 held back, until 2026-12-26: words added to query.py that day
# were chosen by someone who had read them all, so they no longer test anything
# unseen. docs/search-test-2026-12/posts.json does.
EVERYDAY = [
    ("my landlord won't give me back my deposit in Texas", r"Prop\. Code § 92\.10[3-9]"),
    ("landlord changed the locks on me in Florida", r"§ 83\.67"),
    ("no heat in my apartment New York", r"(Real Prop\. Law § 235-B|Mult\. Dwell\. Law § 79|Mult\. Resid)"),
    ("my boss hasn't paid me in Colorado", r"§ 8-4-1\d\d"),
    ("can I get fired for being pregnant", r"(42 U\.S\.C\. § 2000e|42 U\.S\.C\. § 2000gg)"),
    ("how long can they hold me in jail before seeing a judge in California", r"Penal Code § (825|859b|849|821|822)"),
    ("my ex won't let me see my kids in Texas", r"Fam\. Code § (153\.|157\.)"),
    ("can my ex move out of state with our child in Florida", r"§ 61\.13001"),
    ("what happens if I don't pay child support in Georgia", r"§ (19-6-28|19-11-|19-6-)"),
    ("neighbor's tree fell on my house or branches over my fence in California", r"Civ\. Code § (833|834|3346|3479|841)"),
    ("caught with cocaine in Texas", r"Health & Safety Code § 481\.1(15|12|02)"),
    ("someone stole my package off the porch Texas", r"Penal Code § 31\.(03|20)"),
    ("got in a bar fight Pennsylvania", r"18 Pa\. C\.S\. § (2701|2702|5503)"),
    ("threatened me with a gun in Arizona", r"§ 13-120[24]|§ 13-1203"),
    ("my husband hits me Ohio", r"§ (2919\.2[567]|3113\.31)"),
    ("how do I evict a tenant in Georgia", r"§ 44-7-5\d"),
    ("break my lease because I'm in the military", r"50 U\.S\.C\. § 3955"),
    ("how much can they take out of my paycheck for debt", r"15 U\.S\.C\. § 167[1-7]"),
    ("credit report has mistakes", r"15 U\.S\.C\. § 1681"),
    ("car I bought keeps breaking down California", r"Civ\. Code § 179[0-9]"),
    ("contractor took my money and never finished the job California", r"Bus\. & Prof\. Code § 7\d\d\d"),
    ("who gets the house in a divorce Florida", r"§ 61\.075"),
    ("alimony Tennessee", r"§ 36-5-1(21|0\d)"),
    ("get my record cleared Pennsylvania", r"18 Pa\. C\.S\. § 91\d\d"),
    ("can a 16 year old work nights in New York", r"Lab\. Law § 1(4[23]|3[0-4]|7\d)"),
    ("lunch break rules California", r"Lab\. Code § (512|226\.7)"),
    ("drive without insurance Michigan", r"§ 500\.31(01|02)"),
    ("license suspended and still driving Ohio", r"§ 4510\.\d+"),
    ("my kid keeps skipping school Texas", r"(Educ\. Code § 25\.09\d|Educ\. Code § 25\.08|Fam\. Code § 65\.)"),
    ("teacher hit my child Oklahoma", r"(70, § (13-116|6-114|24-100)|21, § 844)"),
    ("make a will Illinois", r"755 ILCS 5/4-"),
    ("do I have to go to jury duty Texas", r"Gov't Code § 62\.\d+"),
    ("posting nude photos of an ex Illinois", r"720 ILCS 5/11-23\.5"),
    ("sell homemade food from my kitchen Texas", r"Health & Safety Code § 437\."),
    ("found an abandoned car on my property Oregon", r"§ (819\.\d+|98\.8\d\d)"),
    ("boss made me work off the clock", r"29 U\.S\.C\. § (206|207|211|215|216|203)"),
    ("disabled and employer won't accommodate me", r"42 U\.S\.C\. § 1211[1-7]"),
    ("denied housing because I have kids", r"42 U\.S\.C\. § 360[2-7]"),
    ("sue someone small claims Washington", r"§ 12\.40\."),
    ("police took my cash", r"(18 U\.S\.C\. § 98[1-5]|amend\. (IV|V|XIV)$|21 U\.S\.C\. § 881)"),
    ("can my landlord raise the rent whenever he wants in California", r"Civ\. Code § (1947\.12|827|1946\.2)"),
    ("roaches and mold in my rental Virginia", r"§ 55\.1-12(20|15|34|44|43)"),
    ("how much notice do I give before moving out in Illinois", r"735 ILCS 5/9-20[57]"),
    ("roommate won't leave my house in Arizona", r"§ (33-13\d\d|12-117\d|33-3\d\d)"),
    ("fired for reporting my company", r"(18 U\.S\.C\. § 1514A|29 U\.S\.C\. § (660|215)|15 U\.S\.C\. § 78u-6|5 U\.S\.C\. § 2302|31 U\.S\.C\. § 3730|12 U\.S\.C\. § 5567|49 U\.S\.C\. § (42121|31105|60129|20109|30171)|41 U\.S\.C\. § 4712)"),
    ("do I get unemployment if I quit in Texas", r"Lab\. Code § 207\.\d+"),
    ("grandparents visitation Michigan", r"§ 722\.27b"),
    ("how do I get full custody in Georgia", r"§ 19-9-[1-9]\d*"),
    ("leaving a kid alone in a car Florida", r"§ 316\.6135"),
    ("pulled over drunk in Wisconsin", r"§ (346\.6[35]|343\.30[57])"),
    ("breaking into a house California", r"Penal Code § (459|460|461|602\.5)"),
    ("someone used my credit card without permission", r"15 U\.S\.C\. § 1643|18 U\.S\.C\. § 1029"),
    ("writing on a wall with spray paint Illinois", r"720 ILCS 5/21-1"),
    ("caught with someone else's prescription pills Florida", r"§ 893\.13|§ 499\.03"),
    ("can I shoot someone breaking into my home in Colorado", r"§ 18-1-70[4-6]"),
    ("my dog bit someone in Ohio", r"§ 955\.\d+"),
    ("neighbor plays loud music all night Texas", r"Penal Code § 42\.01$"),
    ("how old to buy a gun in Florida", r"§ 790\.(065|17|18)"),
    ("get out of jail on bail New York", r"Crim\. Proc\. Law § 5[0-6]\d\.\d+"),
    ("make my ex pay for college New Jersey", r"§ 2A:34-23"),
    ("elderly parent being scammed by caregiver California", r"Welf\. & Inst\. Code § 15(610|657|600|630)|Penal Code § 368"),
    ("used car dealer lied to me Texas", r"(Bus\. & Com\. Code § 17\.4[4-9]|Bus\. & Com\. Code § 17\.50|Occ\. Code § 2301|Transp\. Code § 503)"),
    ("airline lost my bag", r"14 C\.F\.R\. § 254\."),
    ("hospital turned me away without treatment", r"42 U\.S\.C\. § 1395dd"),
    ("get my medical records from the doctor", r"45 C\.F\.R\. § 164\.52[0-8]"),
    ("student loan forgiveness for teachers", r"20 U\.S\.C\. § (1078-10|1087j|1087e)"),
    ("bullying at school New Jersey", r"§ 18A:37-1[3-9]|§ 18A:37-[23]\d"),
    ("lost my job and need to keep my health insurance", r"29 U\.S\.C\. § 116[1-8]|42 U\.S\.C\. § 300bb"),
    ("parking in handicapped spot California", r"Veh\. Code § (2250[78]|22511|4461|42001\.)"),
    ("leaving the scene of an accident New York", r"Veh\. & Traf\. Law § 60[0-5]"),
    ("ran a red light Texas", r"Transp\. Code § (544\.00[4-8]|707\.)"),
    ("putting up a fence between neighbors Vermont", r"24, § 38\d\d"),
    ("collecting rainwater Colorado", r"§ 37-96\.5-10\d"),
    ("dad never signed birth certificate paternity Texas", r"Fam\. Code § 160\.\d+"),
    ("get rid of a tenant's stuff left behind Washington", r"§ 59\.18\.(310|312|595)"),
    ("what happens to my debts when I die Florida", r"§ 733\.(70\d|71\d|707)"),
    ("run a business from home license Nevada", r"§ 76\.1\d\d|§ 278\."),
    ("can cops look through my phone", r"amend\. IV$|18 U\.S\.C\. § 270[1-3]"),
    ("overstayed my visa", r"8 U\.S\.C\. § (1182|1202|1227|1184|1229)"),
    ("bankruptcy will I lose my house", r"11 U\.S\.C\. § (522|1322|362|1325)"),
]


def ask(db, name: str, questions: list[tuple[str, str]]) -> None:
    ranks, times = [], []
    print(f"\n{name}")
    for question, answer in questions:
        start = time.perf_counter()
        results = hybrid_search(db, mend(db, question), limit=10)
        times.append(time.perf_counter() - start)
        rank = next((i for i, r in enumerate(results, 1) if re.search(answer, r["citation"])), None)
        ranks.append(rank)
        first = f"   (first: {results[0]['citation']} {(results[0]['heading'] or '')[:45]})" if rank != 1 and results else ""
        print(f"{rank or 'no':>3}  {times[-1]:5.2f}s  {question}{first}")
    times.sort()
    print(f"\n{len(questions)} questions. Right law first: {sum(r == 1 for r in ranks)}; in the first 3: "
          f"{sum(bool(r) and r <= 3 for r in ranks)}; in the first 10: {sum(bool(r) for r in ranks)}.")
    print(f"Time: median {times[len(times) // 2]:.2f}s, slowest tenth over {times[int(len(times) * 0.9)]:.2f}s.")


# Written before seeing any result, then used to choose words for query.py.
PRACTICE = [
    ("can I be evicted in winter in Connecticut", r"§ 47a-(23|15|42)"),
    ("landlord entering my apartment without notice Arizona", r"§ 33-1343"),
    ("landlord shut off my water Utah", r"§ 57-(22-|36-)"),
    ("bed bugs in my apartment Maine", r"14, § 6021-A"),
    ("late fees on rent North Carolina", r"§ 42-46"),
    ("landlord kept my deposit Ohio", r"§ 5321\.16"),
    ("tenant rights when house is foreclosed Nevada", r"§ (40\.255|107\.087)|§ 118A"),
    ("can I withhold rent if nothing gets fixed Massachusetts", r"ch\. 239, § 8A|ch\. 111, § 127L"),
    ("dui second offense South Carolina", r"§ 56-5-29(30|33|40)"),
    ("refuse breathalyzer Pennsylvania", r"75 Pa\. C\.S\. § (1547|3804)"),
    ("open beer in the car Texas", r"Penal Code § 49\.031"),
    ("driving without a license Virginia", r"§ 46\.2-300"),
    ("reckless driving Nebraska", r"§ 60-6,21[3-7]"),
    ("seat belt law Georgia", r"§ 40-8-76"),
    ("street racing Florida", r"§ 316\.191"),
    ("passing a stopped school bus Indiana", r"§ 9-21-(12|8-52)"),
    ("my neighbor's dog attacked me in Colorado", r"§ 13-21-124|§ 18-9-204\.5"),
    ("animal cruelty Michigan", r"§ 750\.50b?$"),
    ("stalking Wisconsin", r"§ 940\.32$"),
    ("my ex keeps texting me threats Minnesota", r"§ 609\.(749|79|795|748)"),
    ("someone broke into my car Oregon", r"§ 164\.(135|1[34]\d|215|272|04\d)"),
    ("vandalism Tennessee", r"§ 39-14-408"),
    ("arson New Jersey", r"§ 2C:17-1$"),
    ("pickpocket New York", r"Penal Law § (155\.30|155\.25|165\.25)"),
    ("fake id Illinois", r"15 ILCS 335/14"),
    ("trespassing on private land Kansas", r"21-5808"),
    ("hazing Louisiana", r"(14:40\.8|17:1801)"),
    ("prostitution penalties Nevada", r"§ 201\.35[34]"),
    ("how much alimony will I pay in Massachusetts", r"ch\. 208, § (34|48|49|53)"),
    ("child support calculation Indiana", r"§ 31-16-6-1"),
    ("legal separation North Carolina", r"§ 50-(6|7)$"),
    ("common law marriage Colorado", r"§ 14-2-(104|109\.5)"),
    ("adopt my stepchild Florida", r"§ 63\.\d+"),
    ("emancipation of a minor California", r"Fam\. Code § 7[01]\d\d"),
    ("terminate father's parental rights Texas", r"Fam\. Code § 161\.00\d"),
    ("child abuse reporting who has to Ohio", r"§ 2151\.421"),
    ("cousins getting married Kentucky", r"402\.010"),
    ("overtime rules New Mexico", r"§ 50-4-22"),
    ("paid sick leave Arizona", r"§ 23-37[1-5]"),
    ("wages owed after quitting Idaho", r"§ 45-606"),
    ("employer took tips Washington", r"§ 49\.46\.(020|160|010)|§ 49\.52"),
    ("break time for nursing mothers Oregon", r"§ 653\.077"),
    ("workers comp if I get hurt at my job Iowa", r"§ 85\.\d+"),
    ("equal pay women", r"29 U\.S\.C\. § 206"),
    ("employer retaliation safety complaint", r"29 U\.S\.C\. § 660"),
    ("can my boss make me take a lie detector test", r"29 U\.S\.C\. § 200[1-9]"),
    ("contest a will Tennessee", r"§ 32-4-\d+"),
    ("living will Texas", r"Health & Safety Code § 166\.03\d"),
    ("small estate without probate Arizona", r"§ 14-3971"),
    ("transfer on death deed Nebraska", r"§ 76-34\d\d"),
    ("ticket for selling without a permit food truck Georgia", r"§ 26-2-37\d"),
    ("loud party noise disturbing the peace California", r"Penal Code § 415"),
    ("telemarketers keep calling me", r"(47 U\.S\.C\. § 227|15 U\.S\.C\. § 6101|16 C\.F\.R\. § 310)"),
    ("return a car within three days cooling off", r"16 C\.F\.R\. § 429"),
    ("company charged my card without asking subscription", r"15 U\.S\.C\. § (840[1-5]|1693e|1643|1666)"),
    ("payday loan interest limit military", r"10 U\.S\.C\. § 987"),
    ("mail stolen from my mailbox", r"18 U\.S\.C\. § (1708|1702|1705)"),
    ("hacking into a computer", r"18 U\.S\.C\. § 1030"),
    ("bringing drugs across the border", r"21 U\.S\.C\. § 9(52|60)"),
    ("citizenship test requirements", r"8 U\.S\.C\. § 1423|8 C\.F\.R\. § 312"),
    ("marry an immigrant green card", r"8 U\.S\.C\. § (1186a|1151|1154|1255)"),
    ("social security disability who qualifies", r"42 U\.S\.C\. § (423|1382c)|20 C\.F\.R\. § 404\.15"),
    ("not paying federal taxes jail", r"26 U\.S\.C\. § 720[1-3]"),
    ("wheelchair ramp required for stores", r"42 U\.S\.C\. § 1218[1-3]|28 C\.F\.R\. § 36\.3"),
    ("school records privacy parents", r"20 U\.S\.C\. § 1232g|34 C\.F\.R\. § 99"),
    ("special education rights for my child", r"20 U\.S\.C\. § 14(0[01]|1[2-5])"),
    ("copy music illegally", r"17 U\.S\.C\. § (50[1-6]|106|1201)"),
    ("threatening the president", r"18 U\.S\.C\. § 871"),
    ("cruel punishment in prison", r"amend\. VIII$"),
    ("women's sports in college discrimination", r"20 U\.S\.C\. § 1681"),
]


# The December 2026 test of the live site; docs/search-test-2026-12 has the results.
TESTED = Path(__file__).resolve().parents[3] / "docs/search-test-2026-12/searches.json"


def main() -> None:
    db = SessionLocal()
    ask(db, "Questions the search was tuned on", QUESTIONS)
    ask(db, "Everyday questions, first 40", EVERYDAY[:40])
    ask(db, "Everyday questions, last 40", EVERYDAY[40:])
    ask(db, "Practice questions", PRACTICE)
    tested = json.loads(TESTED.read_text("utf-8"))
    ask(db, "Live site test, as typed and with no place chosen",
        [(t["query"], t["expect"]) for t in tested if not t["place"] and t["expect"][0] != "@"])
    # These go first by design, so a miss means a law was renumbered or is gone.
    ask(db, "The main law on common topics, state by state",
        [(f"{topic} {state}", "^(" + "|".join(map(re.escape, laws)) + ")$")
         for topic, by_state in STATE_LAWS.items() for state, laws in by_state.items()])


if __name__ == "__main__":
    main()
