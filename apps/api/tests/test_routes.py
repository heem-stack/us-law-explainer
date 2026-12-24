from datetime import date

from tests.factories import make_code_node, make_jurisdiction, make_statute_version


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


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
