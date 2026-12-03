"""Automated verification tests for the ToICar (ANR-21-CE33-0012) KuzuDB knowledge graph & visualizer."""

from __future__ import annotations

from pathlib import Path

from src.api.server import execute_cypher
from src.graph.queries import (
    query_sample_paper_full_trace,
    query_toicar_domains,
    query_toicar_funding,
    query_toicar_publications,
)
from src.graph.visualizer import PRESET_CYPHER_QUERIES, extract_full_graph
from src.pipeline import build_toicar_database


def test_toicar_end_to_end_graph(tmp_path: Path) -> None:
    """Verify isolated adapters (OpenAIRE + OpenAlex + ROR v2) -> KuzuDB -> HTML visualizer."""
    db_path = tmp_path / "toicar_test_db"
    viz_path = tmp_path / "toicar_graph.html"
    _db, conn, summary = build_toicar_database(
        db_path=db_path, force_refresh=False, recreate_db=True, viz_output=viz_path
    )

    # 1. Verify OpenAlex enriches ToICar with publications (Luyen's observation: 5 works)
    pubs = query_toicar_publications(conn)
    assert len(pubs) >= 5, f"Expected at least 5 OpenAlex publications for ToICar, got {len(pubs)}"
    assert all(p["link_source"] == "OALEX" for p in pubs)

    # 2. Verify ANR -[:FUNDS]-> ToICar and detailed Grant (reference + OpenAlex award ID + dates)
    funding = query_toicar_funding(conn)
    assert len(funding) == 1
    assert funding[0]["anr_code"] == "ANR-21-CE33-0012"
    assert funding[0]["openalex_award_id"] == "G3527574243"
    assert "Agence" in funding[0]["funder"] or "ANR" in funding[0]["funder"]

    # 3. Verify Marie-Hélène's model: Author (Person) -> Affiliation (Date) -> Organization (ROR) + Publication
    trace = query_sample_paper_full_trace(conn)
    assert len(trace) >= 1
    assert trace[0]["date"], "Affiliation date must be populated"
    assert trace[0]["organization"], "Affiliated organization must be populated"

    # 4. Verify hierarchical Domains (COVERS_DOMAIN + SUBDOMAIN_OF)
    domains = query_toicar_domains(conn)
    assert len(domains) >= 1
    assert summary["counts"]["Project"] == 1
    assert summary["counts"]["Grant"] == 1

    # 5. Verify full graph extraction & interactive HTML visualizer export
    full_graph = extract_full_graph(conn)
    assert len(full_graph["nodes"]) >= 60
    assert len(full_graph["edges"]) >= 100
    assert viz_path.exists()
    html_text = viz_path.read_text(encoding="utf-8")
    assert "ToICar" in html_text and "ANR-21-CE33-0012" in html_text

    # 6. Verify single-authoritative-source rule + University != Laboratory + no stale Université Jean Monnet
    for node in full_graph["nodes"]:
        src = node["source"]
        assert src and "+" not in src, f"Node {node['id']} mixes multiple API sources: {src}"
        assert "Jean Monnet" not in str(node["props"].get("name", "")), "Stale cached org leaked into graph!"

    assert summary["counts"]["University"] == 1, "Only UTC should be in University for ToICar"
    assert summary["counts"]["Laboratory"] == 1, "Heudiasyc should be in Laboratory (separate from University)"
    lab_parent = execute_cypher(
        conn, "MATCH (l:Laboratory)-[:PART_OF]->(u:University) RETURN l.name AS lab, u.name AS univ"
    )
    assert lab_parent["row_count"] == 1, "Expected Heudiasyc -[:PART_OF]-> UTC from ROR v2"

    # Verify Lead Investigator (Joelle Al Hage) -> IS_RESPONSIBLE_FOR -> ToICar & Grant -> AWARD -> Heudiasyc
    pi = execute_cypher(conn, "MATCH (a:Author)-[:IS_RESPONSIBLE_FOR]->(p:Project) RETURN a.full_name AS pi")
    assert pi["row_count"] == 1 and "Joelle" in pi["rows"][0]["pi"]
    grant_aw = execute_cypher(conn, "MATCH (g:Grant)-[:AWARD]->(l:Laboratory) RETURN g.amount AS amt, l.name AS lab")
    assert grant_aw["row_count"] == 1 and grant_aw["rows"][0]["amt"] == 304640.0

    # 7. Verify all 6 preset Cypher queries execute cleanly on KuzuDB and return matched nodes
    for preset in PRESET_CYPHER_QUERIES:
        res = execute_cypher(conn, preset["query"])
        assert res["row_count"] >= 1, f"Preset '{preset['title']}' returned 0 rows"
        assert len(res["matched_node_ids"]) >= 1, f"Preset '{preset['title']}' returned 0 matched nodes"
