from datetime import date

from sqlalchemy import event

from app.db import engine
from tests.factories import make_code_node, make_jurisdiction, make_statute_version


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_jurisdictions_returns_all_jurisdictions(client, db_session):
    """JurisdictionOut had no route returning it -- dead schema, and no way
    for a client to enumerate jurisdictions to build a browse UI (spec
    §1.1). Caught in a design-review pass."""
    make_jurisdiction(db_session, level="federal", name="United States", abbreviation="US")
    make_jurisdiction(db_session, level="state", name="California", abbreviation="CA")
    db_session.commit()

    response = client.get("/jurisdictions")
    assert response.status_code == 200
    body = response.json()
    names = {j["name"] for j in body}
    assert {"United States", "California"}.issubset(names)


def test_jurisdiction_code_tree_nests_by_parent(client, db_session):
    jurisdiction = make_jurisdiction(db_session, level="federal", name="United States")
    title = make_code_node(
        db_session, jurisdiction, node_type="title", citation="18 U.S.C.", heading="Crimes", sort_order=18
    )
    section = make_code_node(
        db_session,
        jurisdiction,
        node_type="section",
        parent_id=title.id,
        citation="18 U.S.C. § 1001",
        heading="False statements",
        sort_order=1001,
    )
    db_session.commit()

    response = client.get(f"/jurisdiction/{jurisdiction.id}/code")
    assert response.status_code == 200
    tree = response.json()

    assert len(tree) == 1
    assert tree[0]["id"] == str(title.id)
    assert len(tree[0]["children"]) == 1
    assert tree[0]["children"][0]["id"] == str(section.id)


def test_jurisdiction_not_found(client):
    import uuid

    response = client.get(f"/jurisdiction/{uuid.uuid4()}/code")
    assert response.status_code == 404


def test_statute_history_returns_versions_newest_first(client, db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    make_statute_version(
        db_session,
        node,
        effective_date=date(2000, 1, 1),
        end_date=date(2010, 1, 1),
        status="superseded",
        source_hash="v1",
    )
    make_statute_version(
        db_session,
        node,
        effective_date=date(2010, 1, 1),
        end_date=None,
        status="active",
        source_hash="v2",
    )
    db_session.commit()

    response = client.get(f"/statute/{node.id}/history")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert body[0]["source_hash"] == "v2"
    assert body[1]["source_hash"] == "v1"


def test_statute_detail_includes_full_current_text(client, db_session):
    """Spec §8: GET /statute/:id must return 'current text', not just a
    search snippet or metadata -- caught missing in a design-review pass."""
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="18 U.S.C. § 500")
    version = make_statute_version(db_session, node, raw_text="The full statute text, in full.")
    db_session.commit()

    response = client.get(f"/statute/{node.id}")
    assert response.status_code == 200
    assert response.json()["current_version"]["raw_text"] == "The full statute text, in full."


def test_search_matches_by_citation_even_when_absent_from_raw_text(client, db_session):
    """Spec §5: keyword search must be 'tuned for exact citation lookup'.
    raw_text (statute prose) does not contain the statute's own citation
    string, so a citation-only query must still match via code_node.citation
    -- caught missing in a design-review pass."""
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="18 U.S.C. § 1001")
    make_statute_version(
        db_session,
        node,
        raw_text="Whoever knowingly and willfully falsifies a material fact shall be fined.",
    )
    db_session.commit()

    response = client.get("/search", params={"q": "18 U.S.C. § 1001"})
    assert response.status_code == 200
    body = response.json()
    assert any(r["citation"] == "18 U.S.C. § 1001" for r in body["results"])


def test_search_does_not_issue_a_query_per_result(client, db_session):
    """Regression guard for an N+1 query pattern found during a production
    latency investigation: /search was issuing ~3 queries PER RESULT
    (StatuteVersion, CodeNode, reviewed-summary lookups each done
    individually in a loop) on top of the 3 candidate-ranking queries --
    63 total round trips for a 20-result search, which measured as the
    dominant cost of the request (far more than the keyword/citation/
    semantic queries themselves). Fixed by batch-fetching. This asserts
    the query count stays low and constant regardless of result count, so
    the per-result pattern can't silently come back."""
    jurisdiction = make_jurisdiction(db_session)
    for i in range(8):
        node = make_code_node(db_session, jurisdiction, citation=f"Test Code § {i}")
        make_statute_version(
            db_session,
            node,
            raw_text=f"a shared distinctive phrase snurfquibble statute number {i}",
        )
    db_session.commit()

    query_count = 0

    def _count(conn, cursor, statement, parameters, context, executemany):
        nonlocal query_count
        query_count += 1

    event.listen(engine, "before_cursor_execute", _count)
    try:
        response = client.get("/search", params={"q": "snurfquibble", "limit": 8})
    finally:
        event.remove(engine, "before_cursor_execute", _count)

    assert response.status_code == 200
    assert len(response.json()["results"]) == 8
    # 3 candidate-ranking queries + a small constant number of batch
    # fetches -- NOT ~3 queries per result (which would be ~27 for 8
    # results under the old per-row pattern).
    assert query_count <= 10, f"expected a small constant query count, got {query_count}"


def test_search_excludes_superseded_statute_versions(client, db_session):
    """Found live in production once a code_node first had more than one
    statute_version row (NY, after a text-correction re-ingestion): search
    was returning the same citation twice -- the current version AND its
    superseded predecessor (closed out via end_date, not deleted, per the
    append-only versioning design), both independently searchable and
    rankable. Only the current version (end_date IS NULL, else most
    recently effective -- same rule as get_current_statute_version) should
    ever surface in search results."""
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="Test Code § 25.00 (versioning fixture)")
    make_statute_version(
        db_session,
        node,
        effective_date=date(2015, 1, 1),
        end_date=date(2026, 1, 1),  # superseded -- closed out, not deleted
        status="superseded",
        raw_text="zorquilix wafflebrant old wording with a stray artifact",
        source_hash="old-version",
    )
    make_statute_version(
        db_session,
        node,
        effective_date=date(2026, 1, 1),
        end_date=None,  # current
        status="active",
        raw_text="zorquilix wafflebrant corrected wording",
        source_hash="current-version",
    )
    db_session.commit()

    response = client.get("/search", params={"q": "zorquilix wafflebrant"})
    assert response.status_code == 200
    matches = [r for r in response.json()["results"] if r["citation"] == "Test Code § 25.00 (versioning fixture)"]
    assert len(matches) == 1
    assert "corrected wording" in matches[0]["snippet"]


def test_search_filters_by_jurisdiction(client, db_session):
    """Previously /search had no jurisdiction query param at all -- FastAPI
    silently drops unknown query params rather than erroring, so a
    jurisdiction filter from the frontend was always a no-op: 'browse
    California, then search' returned every jurisdiction's results mixed
    together, mislabeled as being in California. Verified against two real
    jurisdictions (federal + California) with the same matching phrase in
    both, so an unfiltered search would return both -- the filtered search
    must return only the requested jurisdiction's statute."""
    federal = make_jurisdiction(db_session, level="federal", name="United States")
    california = make_jurisdiction(db_session, level="state", name="California", abbreviation="CA")

    federal_node = make_code_node(db_session, federal, citation="18 U.S.C. § 3000")
    make_statute_version(
        db_session,
        federal_node,
        raw_text="a shared distinctive phrase florbnorble appears in both jurisdictions",
    )

    ca_node = make_code_node(db_session, california, citation="Cal. Penal Code § 400")
    make_statute_version(
        db_session,
        ca_node,
        raw_text="a shared distinctive phrase florbnorble appears in both jurisdictions",
    )
    db_session.commit()

    # Unfiltered: both jurisdictions' statutes match.
    unfiltered = client.get("/search", params={"q": "florbnorble"})
    assert unfiltered.status_code == 200
    unfiltered_citations = {r["citation"] for r in unfiltered.json()["results"]}
    assert {"18 U.S.C. § 3000", "Cal. Penal Code § 400"}.issubset(unfiltered_citations)

    # Filtered to California: only the California statute comes back.
    filtered = client.get("/search", params={"q": "florbnorble", "jurisdiction": str(california.id)})
    assert filtered.status_code == 200
    filtered_citations = {r["citation"] for r in filtered.json()["results"]}
    assert filtered_citations == {"Cal. Penal Code § 400"}


def test_search_returns_results_for_keyword_match(client, db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="18 U.S.C. § 2000")
    make_statute_version(
        db_session,
        node,
        raw_text="an extremely distinctive phrase xyzzyquux appears only here",
    )
    db_session.commit()

    response = client.get("/search", params={"q": "xyzzyquux"})
    assert response.status_code == 200
    body = response.json()
    assert len(body["results"]) >= 1
    assert any(r["citation"] == "18 U.S.C. § 2000" for r in body["results"])
