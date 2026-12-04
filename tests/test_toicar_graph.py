"""Automated verification tests for the multi-project UTC (ToICar + MS2T + ROBOTEX) KuzuDB graph & unified visualizer."""

from __future__ import annotations

from pathlib import Path

from src.api.server import execute_cypher
from src.graph.official_exporter import build_all_projects_instances
from src.graph.queries import (
    query_sample_paper_full_trace,
    query_toicar_domains,
    query_toicar_funding,
    query_toicar_publications,
)
from src.graph.visualizer import PRESET_CYPHER_QUERIES, extract_full_graph
from src.pipeline import build_toicar_database


def test_toicar_end_to_end_graph(tmp_path: Path) -> None:
    """Verify isolated adapters (HAL + OpenAIRE + OpenAlex + ROR v2) -> KuzuDB -> unified HTML visualizer."""
    db_path = tmp_path / "toicar_test_db"
    viz_path = tmp_path / "toicar_graph.html"
    _db, conn, summary = build_toicar_database(
        db_path=db_path, force_refresh=False, recreate_db=True, viz_output=viz_path
    )

    # 1. Verify all 3 projects (ToICar, MS2T, ROBOTEX) & their CallForProject records exist
    assert summary["counts"]["Project"] == 3, f"Expected 3 projects, got {summary['counts']['Project']}"
    assert summary["counts"]["CallForProject"] == 3, f"Expected 3 CallForProject nodes, got {summary['counts']['CallForProject']}"

    # 2. Verify HAL Open Science base provides all 5 ToICar publications
    pubs = query_toicar_publications(conn)
    assert len(pubs) >= 5, f"Expected at least 5 HAL publications for ToICar, got {len(pubs)}"
    assert all(p["link_source"] == "HAL" for p in pubs)

    # 3. Verify ANR -[:FUNDS]-> ToICar and detailed CallForProject
    funding = query_toicar_funding(conn)
    assert len(funding) == 1
    assert funding[0]["anr_code"] == "ANR-21-CE33-0012"
    assert funding[0]["openalex_award_id"] == "G3527574243"
    assert "Agence" in funding[0]["funder"] or "ANR" in funding[0]["funder"]

    # 4. Verify Marie-Hélène's model: Author (Person) -> Affiliation (Date, role) -> Organization (ROR) + Publication
    trace = query_sample_paper_full_trace(conn)
    assert len(trace) >= 1
    assert trace[0]["date"], "Affiliation date must be populated"
    assert trace[0]["organization"], "Affiliated organization must be populated"

    # 5. Verify Joelle Al Hage spans multiple projects with BOTH role='leader' (ToICar) and role='member' (MS2T/ROBOTEX)
    joelle_roles = execute_cypher(
        conn,
        """
        MATCH (a:Author)-[:HOLDS_AFFILIATION]->(aff:Affiliation)-[:RECORDED_FOR]->(pub)-[:ASSOCIATED_WITH]->(p:Project)
        WHERE a.full_name CONTAINS 'Al Hage'
        RETURN DISTINCT p.acronym AS proj, aff.role AS role
        """,
    )
    role_pairs = {(r["proj"], r["role"]) for r in joelle_roles["rows"]}
    assert ("ToICar", "leader") in role_pairs, f"Expected Joelle as leader in ToICar, got {role_pairs}"
    assert any(role == "member" for _, role in role_pairs), f"Expected Joelle as member in MS2T/ROBOTEX, got {role_pairs}"

    # 6. Verify HAL domain hierarchy (SUBDOMAIN_OF)
    domains = query_toicar_domains(conn)
    assert len(domains) >= 1
    hal_doms = execute_cypher(conn, "MATCH (c:Domain)-[:SUBDOMAIN_OF]->(p:Domain) RETURN c.id AS child, p.id AS parent")
    assert hal_doms["row_count"] >= 2

    # 7. Verify single-authoritative-source rule + University != Laboratory
    full_graph = extract_full_graph(conn)
    assert len(full_graph["nodes"]) >= 100
    assert len(full_graph["edges"]) >= 200
    for node in full_graph["nodes"]:
        src = node["source"]
        assert src and "+" not in src, f"Node {node['id']} mixes multiple API sources: {src}"

    lab_parent = execute_cypher(
        conn, "MATCH (l:Laboratory)-[:PART_OF]->(u:University) RETURN l.name AS lab, u.name AS univ"
    )
    assert lab_parent["row_count"] >= 1, "Expected Laboratory -[:PART_OF]-> University from ROR v2"

    # 8. Verify CallForProject -> AWARD -> Organization (ToICar = 304640 EUR)
    cfp_aw = execute_cypher(
        conn,
        "MATCH (c:CallForProject {reference: 'ANR-21-CE33-0012'})-[:AWARD]->(l:Laboratory) RETURN c.amount AS amt, l.name AS lab",
    )
    assert cfp_aw["row_count"] == 1 and cfp_aw["rows"][0]["amt"] == 304640.0

    # 9. Verify unified HTML visualizer embeds Official Schema (Call for Project) + all 3 projects' real instances
    assert viz_path.exists()
    html_text = viz_path.read_text(encoding="utf-8")
    assert "Call for Project" in html_text and "ToICar" in html_text and "MS2T" in html_text and "ROBOTEX" in html_text

    diagrams = build_all_projects_instances(conn)
    assert len(diagrams["projects"]) == 4  # 1 combined 3-project linked view + 3 individual projects
    combined = diagrams["projects"][0]
    assert combined["reference"] == "ALL_LINKED"
    assert combined["summary"]["publications"] >= 7  # 5 ToICar + 1 MS2T + 1 ROBOTEX (Joelle Al Hage)
    toicar_layout = next(p for p in diagrams["projects"] if p["reference"] == "ANR-21-CE33-0012")
    assert toicar_layout["summary"]["authors"] == 5
    assert toicar_layout["summary"]["publications"] == 5

    # 10. Verify all preset Cypher queries execute cleanly on KuzuDB
    for preset in PRESET_CYPHER_QUERIES:
        res = execute_cypher(conn, preset["query"])
        assert res["row_count"] >= 1, f"Preset '{preset['title']}' returned 0 rows"
        assert len(res["matched_node_ids"]) >= 1, f"Preset '{preset['title']}' returned 0 matched nodes"
