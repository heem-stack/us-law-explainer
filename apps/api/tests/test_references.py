"""Which laws a law's own words point to. The texts are from real laws."""
import pytest

from app.models import CitationEdge
from app.services.references import mentioned
from tests.factories import make_code_node, make_jurisdiction, make_statute_version


@pytest.mark.parametrize("citation, text, found", [
    ("Ariz. Rev. Stat. § 12-542", "Except as provided in section 12-551 there shall be", ["ariz. rev. stat. § 12-551"]),
    ("Fla. Stat. § 790.17", "punishable as provided in s. 775.082, s. 775.083, or s. 775.084.",
     ["fla. stat. § 775.082", "fla. stat. § 775.083", "fla. stat. § 775.084"]),
    ("Cal. Penal Code § 459", "a house car, as defined in Section 362 of the Vehicle Code, or Section 21 of the Harbors and Navigation Code",
     ["cal. veh. code § 362", "cal. harb. & nav. code § 21"]),
    ("Cal. Civ. Code § 1954", "(commencing with Section 17973) of Chapter 5 of Part 1.5 of Division 13 of the Health and Safety Code",
     ["cal. health & safety code § 17973"]),
    ("Tex. Educ. Code § 49.008", "an exemption under Section 11.13, Tax Code, and may", ["tex. tax code § 11.13"]),
    ("Ohio Rev. Code § 4585.07", "under section 4585.04 of the Revised Code, may", ["ohio rev. code § 4585.04"]),
    ("Okla. Stat. tit. 43A, § 3-460", "pursuant to Section 6-212 of Title 47 of the Oklahoma Statutes.", ["okla. stat. tit. 47, § 6-212"]),
    ("Ind. Code § 27-9-3-14", "in section 18 of this chapter.", ["ind. code § 27-9-3-18"]),
    ("N.Y. Real Prop. Law § 227-E", "of section four hundred sixty-one of this chapter", ["n.y. real prop. law § 461"]),
    ("Mass. Gen. Laws ch. 90, § 7N", "as defined in section seven W", ["mass. gen. laws ch. 90, § 7w"]),
    ("15 U.S.C. § 1643", "required by section 1637(b) of this title or by section 5 of the Act", ["15 u.s.c. § 1637"]),
    ("Or. Rev. Stat. § 90.323", "under ORS 90.324 (1) [2017 c.324 §1; 2019 c.1 §2]", ["or. rev. stat. § 90.324"]),
    ("Utah Code § 1-1-1", "the rules at 42 U.S.C. Sec. 1395 and 45 CFR 164.502", ["42 u.s.c. § 1395", "45 c.f.r. § 164.502"]),
    ("735 ILCS 5/13-202", "Section 13-203 of this Act, or Section 5-6-1 (730 ILCS 5/5-6-1)", ["735 ilcs 5/13-203", "730 ilcs 5/5-6-1"]),
    ("K.S.A. 2-135", "as provided in K.S.A. 26-501 et seq.", ["k.s.a. 26-501"]),
    ("Fla. Stat. § 324.021", "ss. 627.730-627.7405 apply", ["fla. stat. § 627.730"]),
    ("Mont. Code Ann. § 45-5-206", "a person convicted under 45-5-201 or this section", ["mont. code ann. § 45-5-201"]),
    # Numbers that belong to something else, or to nothing we could name.
    ("N.Y. Gen. Mun. Law § 52", "section 758-a or section 353.6 of the family court act", []),
    ("Mich. Comp. Laws § 338.3471", "section 501(c)(3) of the internal revenue code of 1986 and section 11 applies", []),
    ("Ohio Rev. Code § 5502.02", "Section 5a of Article XII, Ohio Constitution.", []),
    ("42 U.S.C. § 1983", "as amended by section 3 and section 4 of the Civil Rights Act", []),
    ("Ariz. Rev. Stat. § 12-542", "§ 12-542. Injury to person. In this section and subsection A of this section", []),
])
def test_mentions(citation, text, found):
    assert mentioned(text, citation) == found


def test_a_law_links_to_the_laws_it_mentions_and_only_to_those_we_hold(client, db_session):
    j = make_jurisdiction(db_session, level="state", name="Arizona")
    law, other = (
        make_code_node(db_session, j, citation=f"Ariz. Rev. Stat. § {n}") for n in ("12-542", "12-551"))
    make_statute_version(db_session, law, raw_text="Except as provided in section 12-551 and section 12-999, two years.")
    db_session.add(CitationEdge(from_node_id=law.id, to_node_id=other.id, edge_type="references"))  # not shown twice
    db_session.flush()
    related = client.get(f"/statute/{law.id}").json()["related_laws"]
    assert [(r["citation"], r["direction"]) for r in related] == [("Ariz. Rev. Stat. § 12-551", "outgoing")]
