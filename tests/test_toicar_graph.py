"""Automated verification tests for the compact 3-project UTC (ToICar + PRETIV + TAURUS) KuzuDB graph & EdgeWatch UI."""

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
    """Verify isolated adapters (HAL + OpenAIRE + OpenAlex + ROR v2) -> KuzuDB -> unified EdgeWatch HTML."""
    db_path = tmp_path / "toicar_test_db"
    viz_path = tmp_path / "toicar_graph.html"
    _db, conn, summary = build_toicar_database(
        db_path=db_path, force_refresh=False, recreate_db=True, viz_output=viz_path
    )

    # 1. Verify all 3 compact projects (ToICar, PRETIV, TAURUS) & their CallForProject records exist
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

    # 5. Verify both leader and member roles exist across the 3 projects + shared researchers (Bonnifait / Xu)
    roles = execute_cypher(conn, "MATCH (a:Affiliation) RETURN DISTINCT a.role AS role")
    role_vals = {r["role"] for r in roles["rows"]}
    assert role_vals == {"leader", "member"}, f"Expected both leader and member roles, got {role_vals}"
    shared = execute_cypher(
        conn,
        """
        MATCH (a:Author)-[:PARTICIPATED_AT]->(p:Project)
        WITH a, count(DISTINCT p) AS n_proj
        WHERE n_proj > 1
        RETURN a.full_name AS name, n_proj
        """,
    )
    assert shared["row_count"] >= 1, "Expected shared ToICar researchers across PRETIV / TAURUS"

    # 6. Verify HAL domain hierarchy (SUBDOMAIN_OF)
    domains = query_toicar_domains(conn)
    assert len(domains) >= 1
    hal_doms = execute_cypher(conn, "MATCH (c:Domain)-[:SUBDOMAIN_OF]->(p:Domain) RETURN c.id AS child, p.id AS parent")
    assert hal_doms["row_count"] >= 2

    # 7. Verify single-authoritative-source rule + University != Laboratory
    full_graph = extract_full_graph(conn)
    assert len(full_graph["nodes"]) >= 60
    assert len(full_graph["edges"]) >= 120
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

    # 9. Verify unified EdgeWatch HTML embeds Official Schema (Call for Project) + all 3 projects
    assert viz_path.exists()
    html_text = viz_path.read_text(encoding="utf-8")
    assert "EdgeWatch" in html_text and "Call for Project" in html_text
    assert "ToICar" in html_text and "PRETIV" in html_text and "TAURUS" in html_text

    diagrams = build_all_projects_instances(conn)
    assert len(diagrams["projects"]) == 4  # 1 combined 3-project linked view + 3 individual projects
    combined = diagrams["projects"][0]
    assert combined["reference"] == "ALL_LINKED"
    assert combined["summary"]["publications"] >= 15  # 5 ToICar + 6 PRETIV + 6 TAURUS
    toicar_layout = next(p for p in diagrams["projects"] if p["reference"] == "ANR-21-CE33-0012")
    assert toicar_layout["summary"]["authors"] == 5
    assert toicar_layout["summary"]["publications"] == 5

    # 10. Verify all 6 preset Cypher queries execute cleanly on KuzuDB
    for preset in PRESET_CYPHER_QUERIES:
        res = execute_cypher(conn, preset["query"])
        assert res["row_count"] >= 1, f"Preset '{preset['title']}' returned 0 rows"
        assert len(res["matched_node_ids"]) >= 1, f"Preset '{preset['title']}' returned 0 matched nodes"

    # 11. Verify HAS_RESEARCH_PRODUCT, HAS_PARTICIPANT & AWARDS relations in KuzuDB
    has_rp = execute_cypher(conn, "MATCH (p:Project)-[:HAS_RESEARCH_PRODUCT]->(pub) RETURN p.acronym, pub.id")
    assert has_rp["row_count"] >= 15, f"Expected >=15 HAS_RESEARCH_PRODUCT edges, got {has_rp['row_count']}"
    has_part = execute_cypher(conn, "MATCH (p:Project)-[:HAS_PARTICIPANT]->(aff:Affiliation) RETURN p.acronym, aff.role")
    assert has_part["row_count"] >= 39, f"Expected >=39 HAS_PARTICIPANT edges, got {has_part['row_count']}"
    awards_call = execute_cypher(conn, "MATCH (f:FundingAgency)-[:AWARDS]->(c:CallForProject) RETURN f.name, c.reference")
    assert awards_call["row_count"] == 3, f"Expected 3 FundingAgency -[:AWARDS]-> CallForProject edges, got {awards_call['row_count']}"

    # 12. Verify ORCID Public API v3.0 enrichment (verified ORCIDs on Authors, single-source='ORCID')
    orcid_res = execute_cypher(
        conn, "MATCH (a:Author) WHERE a.orcid_id <> '' RETURN a.full_name AS name, a.orcid_id AS orcid, a.source AS src"
    )
    assert orcid_res["row_count"] >= 8, f"Expected >=8 ORCID-verified authors, got {orcid_res['row_count']}"
    orcids_by_name = {r["name"]: r["orcid"] for r in orcid_res["rows"]}
    assert orcids_by_name.get("Joelle Al Hage") == "0000-0002-1958-1592"
    assert orcids_by_name.get("Philippe Bonnifait") == "0000-0002-5842-1399"
    assert all(r["src"] == "ORCID" for r in orcid_res["rows"])
