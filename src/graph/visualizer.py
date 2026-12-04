"""Interactive 3D WebGL Graph Visualizer (Linear-inspired UI + dedicated Cypher Dock) exporting KuzuDB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import kuzu

from src.config import DB_DIR, ROOT_DIR
from src.graph.official_exporter import build_all_projects_instances
from src.graph.schema import ALL_NODE_TABLES

NODE_TABLES = list(ALL_NODE_TABLES)

REL_TABLES = [
    "PUBLISHED_IN",
    "PRESENTED_AT",
    "PART_OF",
    "AUTHORED",
    "HOLDS_AFFILIATION",
    "AFFILIATED_AT",
    "RECORDED_FOR",
    "ASSOCIATED_WITH",
    "FUNDED_BY",
    "FUNDS",
    "AWARDS",
    "AWARD",
    "SUPPORTS",
    "PARTICIPATES_IN_PROJECT",
    "PARTICIPATED_AT",
    "IS_RESPONSIBLE_FOR",
    "COVERS_DOMAIN",
    "TARGETS_DOMAIN",
    "SUBDOMAIN_OF",
    "APPLICANT_OF",
    "INVENTED",
    "CLASSIFIED_IN",
]

PRESET_CYPHER_QUERIES: list[dict[str, str]] = [
    {
        "title": "Projetos & Call for Project (ToICar, MS2T, ROBOTEX)",
        "title_fr": "Projets & Call for Project (ToICar, MS2T, ROBOTEX)",
        "title_en": "Projects & Call for Project (ToICar, MS2T, ROBOTEX)",
        "desc": "FundingAgency -[:FUNDS]-> Project + CallForProject",
        "desc_fr": "FundingAgency -[:FUNDS]-> Project + CallForProject",
        "desc_en": "FundingAgency -[:FUNDS]-> Project + CallForProject",
        "query": (
            "MATCH (f:FundingAgency)-[rf:FUNDS]->(p:Project)\n"
            "OPTIONAL MATCH (f)-[:AWARDS]->(c:CallForProject)-[:SUPPORTS]->(p)\n"
            "RETURN f, c, p, p.acronym AS project, p.reference AS anr_code, "
            "c.openalex_award_id AS award_id, c.amount AS amount, c.currency AS currency, c.scheme AS scheme"
        ),
    },
    {
        "title": "Joelle Al Hage — Projetos, Afiliações e Roles (leader/member)",
        "title_fr": "Joelle Al Hage — Projets, Affiliations et Rôles (leader/member)",
        "title_en": "Joelle Al Hage — Projects, Affiliations & Roles (leader/member)",
        "desc": "Testa afiliação temporal e papel leader vs member entre projetos",
        "desc_fr": "Teste l'affiliation temporelle et le rôle leader vs member",
        "desc_en": "Tests temporal affiliation & leader vs member role across projects",
        "query": (
            "MATCH (a:Author)-[:HOLDS_AFFILIATION]->(aff:Affiliation)-[:RECORDED_FOR]->(pub)-[:ASSOCIATED_WITH]->(p:Project)\n"
            "WHERE a.full_name CONTAINS 'Al Hage'\n"
            "MATCH (aff)-[:AFFILIATED_AT]->(org)\n"
            "RETURN a, aff, pub, p, org, p.acronym AS project, aff.role AS role, "
            "aff.affiliation_date AS date, org.name AS organization, pub.title AS publication\n"
            "ORDER BY aff.affiliation_date DESC"
        ),
    },
    {
        "title": "Coautores compartilhados entre ToICar, MS2T e ROBOTEX",
        "title_fr": "Co-auteurs partagés entre ToICar, MS2T et ROBOTEX",
        "title_en": "Shared Co-authors across ToICar, MS2T & ROBOTEX",
        "desc": "Pessoas que participam de mais de um projeto no grafo",
        "desc_fr": "Personnes participant à plusieurs projets dans le graphe",
        "desc_en": "Researchers participating in multiple projects in the graph",
        "query": (
            "MATCH (a:Author)-[:PARTICIPATED_AT]->(p:Project)\n"
            "WITH a, collect(DISTINCT p.acronym) AS projects, count(DISTINCT p) AS n_proj\n"
            "WHERE n_proj > 1\n"
            "RETURN a, a.full_name AS researcher, a.id_hal AS id_hal, n_proj AS project_count, projects\n"
            "ORDER BY n_proj DESC, researcher ASC"
        ),
    },
    {
        "title": "5 Publicações do ToICar (Journal / Conference)",
        "title_fr": "5 Publications de ToICar (Journal / Conférence)",
        "title_en": "5 ToICar Publications (Journal / Conference)",
        "desc": "JournalArticle -> Journal e ConferencePaper -> Conference",
        "desc_fr": "JournalArticle -> Journal et ConferencePaper -> Conference",
        "desc_en": "JournalArticle -> Journal and ConferencePaper -> Conference",
        "query": (
            "MATCH (pub)-[r:ASSOCIATED_WITH]->(p:Project {reference: 'ANR-21-CE33-0012'})\n"
            "OPTIONAL MATCH (pub)-[:PUBLISHED_IN]->(j:Journal)\n"
            "OPTIONAL MATCH (pub)-[:PRESENTED_AT]->(c:Conference)\n"
            "RETURN pub, p, j, c, label(pub) AS class_type, pub.publication_date AS date, "
            "pub.title AS title, COALESCE(j.title, c.title, '—') AS container\n"
            "ORDER BY pub.publication_date DESC"
        ),
    },
    {
        "title": "Domínios HAL e Hierarquia (SUBDOMAIN_OF)",
        "title_fr": "Domaines HAL et Hiérarchie (SUBDOMAIN_OF)",
        "title_en": "HAL Domains & Hierarchy (SUBDOMAIN_OF)",
        "desc": "Hierarquia oficial de domínios HAL (0.* ← 1.*)",
        "desc_fr": "Hiérarchie officielle des domaines HAL (0.* ← 1.*)",
        "desc_en": "Official HAL domain hierarchy (0.* ← 1.*)",
        "query": (
            "MATCH (child:Domain)-[:SUBDOMAIN_OF]->(parent:Domain)\n"
            "RETURN child, parent, child.id AS hal_code, child.name AS subdomain, "
            "parent.name AS parent_domain, child.scheme AS scheme"
        ),
    },
    {
        "title": "Universidades, Laboratórios & Agências (ROR v2)",
        "title_fr": "Universités, Laboratoires & Agences (ROR v2)",
        "title_en": "Universities, Laboratories & Agencies (ROR v2)",
        "desc": "University, Laboratory (PART_OF University) e FundingAgency",
        "desc_fr": "University, Laboratory (PART_OF University) et FundingAgency",
        "desc_en": "University, Laboratory (PART_OF University) and FundingAgency",
        "query": (
            "MATCH (o:University:Laboratory:FundingAgency:Company:Organization)\n"
            "OPTIONAL MATCH (o)-[:PART_OF]->(parent:University)\n"
            "RETURN o, parent, label(o) AS class_type, o.name AS name, "
            "parent.name AS part_of_university, o.ror AS ror, o.city AS city, o.source AS source"
        ),
    },
]


def _node_label(table: str, props: dict[str, Any]) -> str:
    if table == "Project":
        return str(props.get("acronym") or props.get("reference") or props.get("id"))
    if table == "CallForProject":
        return f"Call {props.get('reference') or props.get('openalex_award_id')}"
    if table in ("Publication", "JournalArticle", "ConferencePaper", "BookChapter"):
        title = str(props.get("title") or props.get("id"))
        return title[:40] + ("…" if len(title) > 40 else "")
    if table in ("Journal", "Conference", "Book"):
        title = str(props.get("title") or props.get("id"))
        return title[:30] + ("…" if len(title) > 30 else "")
    if table in ("Organization", "University", "Company", "FundingAgency", "Laboratory"):
        return str(props.get("acronym") or props.get("name") or props.get("id"))[:28]
    if table in ("Person", "Author"):
        return str(props.get("full_name") or props.get("id"))
    if table == "Affiliation":
        return f"Aff ({props.get('affiliation_date') or '?'})"
    if table == "Domain":
        lbl = str(props.get("name") or props.get("id"))
        return lbl[:28] + ("…" if len(lbl) > 28 else "")
    if table == "Patent":
        return str(props.get("patent_id") or props.get("title") or props.get("id"))
    return str(props.get("id"))


def extract_full_graph(conn: kuzu.Connection) -> dict[str, Any]:
    """Query KuzuDB for every node and every relationship."""
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for tbl in NODE_TABLES:
        res = conn.execute(f"MATCH (n:{tbl}) RETURN n")
        while res.has_next():
            raw = res.get_next()[0]
            props = {k: v for k, v in raw.items() if not k.startswith("_")}
            nodes.append(
                {
                    "id": props["id"],
                    "table": tbl,
                    "label": _node_label(tbl, props),
                    "source": str(props.get("source") or ""),
                    "props": props,
                }
            )

    for rel in REL_TABLES:
        res = conn.execute(f"MATCH (a)-[r:{rel}]->(b) RETURN a.id, b.id, r")
        while res.has_next():
            from_id, to_id, raw_r = res.get_next()
            r_props = {k: v for k, v in raw_r.items() if not k.startswith("_")}
            edges.append(
                {
                    "source": from_id,
                    "target": to_id,
                    "rel": rel,
                    "dataSource": str(r_props.get("source") or ""),
                    "props": r_props,
                }
            )

    return {"nodes": nodes, "edges": edges}


def export_graph_html(conn: kuzu.Connection, output_path: Path) -> Path:
    """Export the unified Linear-inspired 3D WebGL visualizer + Official Schema + Real Instances."""
    graph_data = extract_full_graph(conn)
    diagrams_data = build_all_projects_instances(conn)
    payload_json = json.dumps(graph_data, ensure_ascii=False)
    presets_json = json.dumps(PRESET_CYPHER_QUERIES, ensure_ascii=False)
    diagrams_json = json.dumps(diagrams_data, ensure_ascii=False)
    html = (
        _HTML_TEMPLATE
        .replace("__GRAPH_DATA_JSON__", payload_json)
        .replace("__PRESETS_JSON__", presets_json)
        .replace("__DIAGRAMS_JSON__", diagrams_json)
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ToICar — Hybrid RKG</title>
  <script src="https://unpkg.com/three@0.160.0/build/three.min.js"></script>
  <script src="https://unpkg.com/three-spritetext@1.9.1/dist/three-spritetext.min.js"></script>
  <script src="https://unpkg.com/3d-force-graph@1.73.4/dist/3d-force-graph.min.js"></script>
  <style>
    :root {
      /* Linear.app dark design tokens */
      --bg-canvas: #08090a;
      --bg-panel: #0f1012;
      --bg-elevated: #16171a;
      --bg-hover: #1d1e22;
      --border: rgba(255, 255, 255, 0.08);
      --border-strong: rgba(255, 255, 255, 0.14);
      --text-primary: #f7f8f8;
      --text-secondary: #8a8f98;
      --text-muted: #5c6068;
      --accent: #5e6ad2;
      --accent-hover: #6c78e0;
      --accent-soft: rgba(94, 106, 210, 0.16);
      --danger: #e5484d;
      --ok: #30a46c;
      --font-sans: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: var(--font-sans);
      background: var(--bg-canvas);
      color: var(--text-primary);
      height: 100vh;
      display: flex;
      overflow: hidden;
      font-size: 13px;
      -webkit-font-smoothing: antialiased;
    }

    /* Scrollbars */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.12); border-radius: 3px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(255, 255, 255, 0.22); }

    /* Keycap shortcut badges */
    kbd {
      font-family: var(--font-sans);
      font-size: 10px;
      font-weight: 500;
      color: var(--text-secondary);
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border-strong);
      border-radius: 4px;
      padding: 1px 4px;
      margin-left: 4px;
    }

    /* Buttons (Linear crisp micro-buttons) */
    .btn {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      background: var(--bg-elevated);
      color: var(--text-primary);
      border: 1px solid var(--border-strong);
      border-radius: 6px;
      padding: 4.5px 9px;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      transition: background 0.12s, border-color 0.12s;
      white-space: nowrap;
    }
    .btn:hover { background: var(--bg-hover); border-color: rgba(255, 255, 255, 0.2); }
    .btn.primary {
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
    }
    .btn.primary:hover { background: var(--accent-hover); border-color: var(--accent-hover); }
    .btn.ghost {
      background: transparent;
      border-color: transparent;
      color: var(--text-secondary);
    }
    .btn.ghost:hover { background: var(--bg-hover); color: var(--text-primary); }
    .btn.active-toggle {
      background: var(--accent-soft);
      border-color: rgba(94, 106, 210, 0.45);
      color: #c4cbff;
    }
    .btn.danger {
      background: rgba(229, 72, 77, 0.12);
      border-color: rgba(229, 72, 77, 0.35);
      color: #ff8a8e;
    }

    /* ==================== LEFT SIDEBAR (Linear Navigation & Filters) ==================== */
    aside.left-rail {
      width: 236px;
      min-width: 236px;
      background: var(--bg-panel);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .ws-header {
      height: 44px;
      padding: 0 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid var(--border);
    }
    .ws-brand {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 600;
      font-size: 13px;
      letter-spacing: -0.01em;
    }
    .ws-logo {
      width: 18px;
      height: 18px;
      border-radius: 5px;
      background: var(--accent);
      display: grid;
      place-items: center;
      font-size: 10px;
      font-weight: 700;
      color: #fff;
    }
    .ws-badge {
      font-size: 10.5px;
      color: var(--text-secondary);
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      padding: 1px 6px;
      border-radius: 999px;
    }

    .rail-search {
      padding: 10px 10px 6px;
    }
    .input {
      width: 100%;
      background: var(--bg-canvas);
      border: 1px solid var(--border);
      color: var(--text-primary);
      border-radius: 6px;
      padding: 6px 9px;
      font-size: 12px;
      outline: none;
      transition: border-color 0.12s;
    }
    .input:focus { border-color: var(--accent); }
    .input::placeholder { color: var(--text-muted); }

    .rail-section {
      padding: 8px 10px 4px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 11px;
      font-weight: 500;
      color: var(--text-muted);
    }
    .rail-nav-group { padding: 2px 6px 6px; display: flex; flex-direction: column; gap: 1px; }
    .nav-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 5px 8px;
      border-radius: 6px;
      color: var(--text-secondary);
      font-size: 12px;
      cursor: pointer;
      user-select: none;
      text-decoration: none;
      transition: background 0.1s, color 0.1s;
    }
    .nav-item:hover { background: var(--bg-hover); color: var(--text-primary); }
    .nav-item.active { background: var(--bg-elevated); color: var(--text-primary); }
    .nav-item.off { opacity: 0.38; text-decoration: line-through; }
    .nav-left { display: flex; align-items: center; gap: 8px; min-width: 0; }
    .nav-left span.txt { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .count-tag { font-size: 11px; color: var(--text-muted); font-variant-numeric: tabular-nums; }
    .dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }

    .rail-scroll { flex: 1; overflow-y: auto; padding-bottom: 12px; }
    .node-mini-row {
      display: flex;
      align-items: center;
      gap: 7px;
      padding: 4px 8px;
      border-radius: 5px;
      font-size: 11.5px;
      color: var(--text-secondary);
    }
    .node-mini-row:hover { background: var(--bg-hover); color: var(--text-primary); }
    .node-mini-row input { cursor: pointer; accent-color: var(--accent); }
    .node-mini-lbl { flex: 1; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .node-mini-lbl.hidden-lbl { opacity: 0.35; text-decoration: line-through; }

    /* ==================== CENTER WORKSPACE (3D Canvas + Separate Bottom Cypher Dock) ==================== */
    .center-col {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
      overflow: hidden;
    }
    .topbar {
      height: 44px;
      background: var(--bg-panel);
      border-bottom: 1px solid var(--border);
      padding: 0 14px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .breadcrumb {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12.5px;
      color: var(--text-secondary);
    }
    .breadcrumb strong { color: var(--text-primary); font-weight: 500; }
    .sep { color: var(--text-muted); }
    .spacer { flex: 1; }

    .stage {
      flex: 1;
      position: relative;
      min-height: 220px;
      overflow: hidden;
      background: var(--bg-canvas);
    }
    #graph3d { width: 100%; height: 100%; }
    .canvas-hint {
      position: absolute;
      bottom: 10px;
      left: 12px;
      font-size: 11px;
      color: var(--text-muted);
      background: rgba(15, 16, 18, 0.85);
      border: 1px solid var(--border);
      padding: 4px 9px;
      border-radius: 6px;
      pointer-events: none;
    }

    /* ==================== DEDICATED BOTTOM CYPHER DOCK (SEPARATE FROM NODE INSPECTOR) ==================== */
    section.cypher-dock {
      height: 270px;
      min-height: 180px;
      background: var(--bg-panel);
      border-top: 1px solid var(--border-strong);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      transition: height 0.15s ease;
    }
    section.cypher-dock.collapsed {
      height: 0;
      min-height: 0;
      border-top: none;
    }
    .dock-header {
      height: 36px;
      padding: 0 12px;
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      gap: 10px;
      background: #121316;
    }
    .dock-title {
      font-size: 11.5px;
      font-weight: 600;
      color: var(--text-primary);
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .dock-status {
      font-size: 11px;
      color: var(--text-secondary);
      font-family: var(--font-mono);
    }
    .dock-status.ok { color: var(--ok); }
    .dock-status.err { color: var(--danger); }

    .dock-body {
      flex: 1;
      display: grid;
      grid-template-columns: 230px 1fr 1.25fr;
      overflow: hidden;
    }
    .dock-presets {
      border-right: 1px solid var(--border);
      overflow-y: auto;
      padding: 6px;
      display: flex;
      flex-direction: column;
      gap: 3px;
      background: #0c0d0f;
    }
    .preset-item {
      text-align: left;
      background: transparent;
      border: 1px solid transparent;
      border-radius: 6px;
      padding: 6px 8px;
      cursor: pointer;
      transition: background 0.1s, border-color 0.1s;
    }
    .preset-item:hover { background: var(--bg-hover); border-color: var(--border); }
    .preset-item.active { background: var(--bg-elevated); border-color: rgba(94, 106, 210, 0.5); }
    .preset-item strong { display: block; font-size: 11.5px; font-weight: 500; color: var(--text-primary); }
    .preset-item span { display: block; font-size: 10.5px; color: var(--text-muted); margin-top: 2px; }

    .dock-editor {
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      padding: 8px 10px;
      gap: 8px;
      background: var(--bg-canvas);
    }
    .cypher-textarea {
      flex: 1;
      width: 100%;
      resize: none;
      background: transparent;
      border: none;
      color: #e4e6eb;
      font-family: var(--font-mono);
      font-size: 11.5px;
      line-height: 1.5;
      outline: none;
    }
    .editor-bar {
      display: flex;
      align-items: center;
      gap: 8px;
      padding-top: 6px;
      border-top: 1px solid var(--border);
    }
    .check-inline {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 11.5px;
      color: var(--text-secondary);
      cursor: pointer;
    }
    .check-inline input { accent-color: var(--accent); cursor: pointer; }

    .dock-results {
      overflow: auto;
      background: var(--bg-panel);
    }
    .res-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 11.5px;
    }
    .res-table th {
      position: sticky;
      top: 0;
      background: #141518;
      color: var(--text-secondary);
      font-weight: 500;
      font-family: var(--font-mono);
      font-size: 10.5px;
      text-align: left;
      padding: 7px 10px;
      border-bottom: 1px solid var(--border);
      white-space: nowrap;
    }
    .res-table td {
      padding: 6px 10px;
      border-bottom: 1px solid var(--border);
      color: var(--text-primary);
      vertical-align: top;
      max-width: 260px;
      word-break: break-word;
    }
    .res-table tbody tr:hover { background: var(--bg-hover); }
    .empty-state {
      padding: 18px 16px;
      color: var(--text-muted);
      font-size: 12px;
      line-height: 1.5;
    }

    /* ==================== RIGHT SIDEBAR (DEDICATED NODE INSPECTOR ONLY) ==================== */
    aside.right-inspector {
      width: 315px;
      min-width: 315px;
      background: var(--bg-panel);
      border-left: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    aside.right-inspector.collapsed { display: none; }
    .insp-top {
      height: 44px;
      padding: 0 14px;
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      font-weight: 500;
      color: var(--text-secondary);
    }
    .insp-hero {
      padding: 14px;
      border-bottom: 1px solid var(--border);
    }
    .insp-class {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      font-weight: 500;
      color: var(--text-secondary);
      background: var(--bg-elevated);
      border: 1px solid var(--border);
      padding: 2px 8px;
      border-radius: 999px;
      margin-bottom: 8px;
    }
    .insp-title {
      font-size: 14.5px;
      font-weight: 600;
      line-height: 1.35;
      letter-spacing: -0.01em;
      word-break: break-word;
    }
    .insp-actions { display: flex; gap: 6px; margin-top: 10px; flex-wrap: wrap; }
    .insp-scroll { flex: 1; overflow-y: auto; padding: 12px 14px 20px; }
    .sec-label {
      font-size: 11px;
      font-weight: 500;
      color: var(--text-muted);
      margin: 14px 0 6px;
    }
    .sec-label:first-child { margin-top: 0; }
    .kv-list {
      border: 1px solid var(--border);
      border-radius: 7px;
      overflow: hidden;
      background: var(--bg-canvas);
    }
    .kv-row {
      padding: 7px 10px;
      border-bottom: 1px solid var(--border);
      font-size: 11.5px;
    }
    .kv-row:last-child { border-bottom: none; }
    .kv-k { font-family: var(--font-mono); font-size: 10.5px; color: var(--text-muted); margin-bottom: 2px; }
    .kv-v { color: var(--text-primary); word-break: break-word; line-height: 1.4; }
    .edge-card {
      padding: 7px 9px;
      border: 1px solid var(--border);
      border-radius: 6px;
      margin-bottom: 5px;
      background: var(--bg-canvas);
      font-size: 11.5px;
      cursor: pointer;
      transition: border-color 0.12s, background 0.12s;
    }
    .edge-card:hover { border-color: var(--border-strong); background: var(--bg-hover); }
    .rel-code { font-family: var(--font-mono); font-size: 10.5px; color: #9ea8ff; }

    /* ==================== WORKSPACE TABS & INCORPORATED SCHEMA EXPLORER (Linear style) ==================== */
    .seg-tabs {
      display: inline-flex;
      background: var(--bg-canvas);
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 2px;
      gap: 2px;
    }
    .seg-tab {
      background: transparent;
      border: none;
      color: var(--text-secondary);
      padding: 4px 10px;
      border-radius: 5px;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.12s;
    }
    .seg-tab:hover { color: var(--text-primary); }
    .seg-tab.active { background: var(--bg-elevated); color: var(--text-primary); }

    .workspace-pane { display: none; flex: 1; overflow: hidden; }
    .workspace-pane.active { display: flex; }

    .schema-shell { flex: 1; display: flex; flex-direction: column; overflow: hidden; background: var(--bg-canvas); }
    .schema-subbar {
      height: 40px;
      background: var(--bg-panel);
      border-bottom: 1px solid var(--border);
      padding: 0 14px;
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .src-chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 3px 9px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--bg-elevated);
      color: var(--text-secondary);
      font-size: 11.5px;
      cursor: pointer;
    }
    .src-chip:hover { color: var(--text-primary); border-color: var(--border-strong); }
    .src-chip.active {
      color: var(--text-primary);
      border-color: var(--accent);
      background: var(--accent-soft);
    }
    .schema-body { flex: 1; display: flex; overflow: hidden; }
    .schema-subview { display: none; width: 100%; height: 100%; overflow: hidden; }
    .schema-subview.active { display: flex; }

    .svg-stage {
      flex: 1;
      position: relative;
      overflow: hidden;
      background: radial-gradient(circle at 1px 1px, rgba(255,255,255,0.06) 1px, transparent 0) 0 0 / 24px 24px, var(--bg-canvas);
      cursor: grab;
    }
    .svg-stage:active { cursor: grabbing; }
    svg#schemaSvg { width: 100%; height: 100%; display: block; }
    .svg-zoom {
      position: absolute;
      bottom: 12px;
      left: 12px;
      display: flex;
      gap: 4px;
      background: var(--bg-panel);
      border: 1px solid var(--border);
      padding: 3px;
      border-radius: 7px;
    }
    .s-node { cursor: pointer; transition: opacity 0.15s; }
    .s-node.dimmed { opacity: 0.16; }
    .s-node.selected .s-rect { stroke: #f7f8f8 !important; stroke-width: 2.4px !important; }
    .s-edge { cursor: pointer; transition: opacity 0.15s; }
    .s-edge.dimmed { opacity: 0.1; }
    .s-edge-path { fill: none; }
    .s-edge.selected .s-edge-path { stroke: #5e6ad2 !important; stroke-width: 2.6px !important; }

    .badge-src {
      display: inline-block;
      padding: 1px 6px;
      border-radius: 4px;
      font-size: 10px;
      font-weight: 600;
      color: #fff;
      font-family: var(--font-mono);
    }
    .badge-HAL   { background: #ca8a04; }
    .badge-OAIRE { background: #2563eb; }
    .badge-OALEX { background: #7c3aed; }
    .badge-ROR   { background: #d97706; }
    .badge-SCANR { background: #16a34a; }
    .d-node { cursor: pointer; transition: opacity 0.14s; }
    .d-node.dimmed { opacity: 0.14; }
    .d-node.selected .box-rect { stroke-width: 2.5px !important; }
    .d-edge { transition: opacity 0.14s; }
    .d-edge.dimmed { opacity: 0.08; }
    .d-edge path { fill: none; }
    .proj-bar { display: none; align-items: center; gap: 6px; }
    .proj-bar.visible { display: flex; }

    .matrix-box {
      flex: 1;
      display: flex;
      flex-direction: column;
      padding: 14px 18px;
      overflow: hidden;
      background: var(--bg-canvas);
    }
    .matrix-scroll {
      flex: 1;
      overflow: auto;
      border: 1px solid var(--border);
      border-radius: 8px;
      background: var(--bg-panel);
      margin-top: 10px;
    }
    .api-grid {
      flex: 1;
      overflow-y: auto;
      padding: 18px 20px;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
      gap: 14px;
      align-content: start;
      background: var(--bg-canvas);
    }
    .api-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .api-code {
      background: var(--bg-canvas);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px 10px;
      font-family: var(--font-mono);
      font-size: 11px;
      color: #9ea8ff;
      line-height: 1.5;
    }
  </style>
</head>
<body>

<!-- LEFT NAVIGATION & FILTERS RAIL -->
<aside class="left-rail">
  <div class="ws-header">
    <div class="ws-brand">
      <div class="ws-logo">H</div>
      <span>Hybrid RKG</span>
    </div>
    <span class="ws-badge">KuzuDB</span>
  </div>

  <div class="rail-search">
    <input type="text" id="searchInput" class="input" placeholder="Buscar nó + Enter..." />
  </div>

  <div class="rail-section"><span data-i18n="workspace">Workspace</span></div>
  <div class="rail-nav-group">
    <div class="nav-item active" id="navGraphTab"><span class="nav-left"><span class="txt" data-i18n="tab_graph_full">Grafo 3D (UTC)</span></span><span class="count-tag">3D</span></div>
    <div class="nav-item" id="navOfficialTab"><span class="nav-left"><span class="txt" data-i18n="tab_official">Esquema Oficial</span></span><span class="count-tag">HAL</span></div>
    <div class="nav-item" id="navInstancesTab"><span class="nav-left"><span class="txt" data-i18n="tab_instances">Instâncias Reais</span></span><span class="count-tag" id="projCountBadge">3</span></div>
  </div>

  <div class="rail-section"><span data-i18n="view_3d">Escopo &amp; Visualização 3D</span></div>
  <div class="rail-nav-group">
    <div class="nav-item active" id="scopeJoelleBtn"><span class="nav-left"><span class="txt">Joelle Al Hage (3 Proj.)</span></span><span class="count-tag">Rápido</span></div>
    <div class="nav-item" id="scopeToicarBtn"><span class="nav-left"><span class="txt">Apenas ToICar</span></span><span class="count-tag">5 pubs</span></div>
    <div class="nav-item" id="presetCleanBtn"><span class="nav-left"><span class="txt" data-i18n="clean_view">Todos (sem Aff)</span></span><span class="count-tag" data-i18n="no_aff">leve</span></div>
    <div class="nav-item" id="presetAllBtn"><span class="nav-left"><span class="txt" data-i18n="full_graph">Grafo Completo</span></span><span class="count-tag" id="totalNodesCount"></span></div>
  </div>

  <div class="rail-scroll">
    <div class="rail-section">
      <span data-i18n="classes_filter">Classes (ocultar / mostrar)</span>
    </div>
    <div class="rail-nav-group" id="typeList"></div>

    <div class="rail-section" style="margin-top:6px;">
      <span data-i18n="individual_nodes">Nós Individuais</span>
      <span style="cursor:pointer;color:var(--accent);" id="showAllNodesBtn" data-i18n="restore">Restaurar</span>
    </div>
    <div style="padding: 2px 10px 6px;">
      <input type="text" id="listSearch" class="input" placeholder="Filtrar nó individual..." />
    </div>
    <div class="rail-nav-group" id="nodesChecklist"></div>
  </div>
</aside>

<!-- CENTER: TOPBAR + WORKSPACE TABS (Grafo 3D | Schema Explorer) -->
<div class="center-col">
  <div class="topbar">
    <div class="breadcrumb">
      <span>UTC</span>
      <span class="sep">/</span>
      <strong>ToICar + MS2T + ROBOTEX</strong>
    </div>
    <span class="ws-badge" id="statsPill"></span>
    <div class="spacer"></div>
    <div id="graphTopControls" style="display:flex;align-items:center;gap:6px;">
      <button class="btn ghost" id="toggleLabelsBtn">Rótulos 3D: ON</button>
      <button class="btn ghost" id="resetCamBtn" data-i18n="center">Centralizar</button>
      <button class="btn active-toggle" id="toggleCypherDockBtn"><span data-i18n="cypher_console">Console Cypher</span> <kbd>⌃J</kbd></button>
      <button class="btn ghost" id="toggleInspectorBtn" data-i18n="inspector">Inspetor</button>
    </div>
    <div class="seg-tabs" id="langSwitcher" title="Idioma / Langue / Language" style="margin-left:6px;">
      <button class="seg-tab active" data-lang="pt">PT</button>
      <button class="seg-tab" data-lang="fr">FR</button>
      <button class="seg-tab" data-lang="en">EN</button>
    </div>
  </div>

  <!-- WORKSPACE 1: 3D GRAPH + DEDICATED BOTTOM CYPHER DOCK -->
  <div id="wsGraph" class="workspace-pane active" style="flex-direction:column;">
    <div class="stage">
      <div id="graph3d"></div>
      <div class="canvas-hint" data-i18n="canvas_hint">Arraste: girar 3D • Scroll: zoom • Clique no nó: inspecionar à direita</div>
    </div>

    <!-- DEDICATED CYPHER DOCK (COMPLETELY SEPARATE FROM NODE INSPECTOR) -->
    <section class="cypher-dock" id="cypherDock">
      <div class="dock-header">
        <div class="dock-title" data-i18n="cypher_dock_title">Console Cypher (KuzuDB)</div>
        <span class="dock-status" id="cypherStatus">Pronto — selecione uma consulta ou escreva Cypher</span>
        <div class="spacer"></div>
        <button class="btn ghost" id="closeDockBtn" style="padding:2px 7px;" data-i18n="hide">Ocultar</button>
      </div>
      <div class="dock-body">
        <div class="dock-presets" id="presetGrid"></div>
        <div class="dock-editor">
          <textarea id="cypherInput" class="cypher-textarea" spellcheck="false" placeholder="MATCH (n) RETURN n LIMIT 10"></textarea>
          <div class="editor-bar">
            <button class="btn primary" id="runCypherBtn"><span data-i18n="run">Executar</span> <kbd style="color:#fff;border-color:rgba(255,255,255,0.25);">⌃↵</kbd></button>
            <label class="check-inline">
              <input type="checkbox" id="filterGraphByCypher" checked />
              <span data-i18n="filter_3d">Filtrar grafo 3D</span>
            </label>
            <div class="spacer"></div>
            <button class="btn ghost" id="clearCypherFilterBtn" data-i18n="clear_filter">Limpar filtro</button>
          </div>
        </div>
        <div class="dock-results" id="cypherResults">
          <div class="empty-state" data-i18n="cypher_empty">Clique em uma consulta pronta à esquerda ou pressione <strong>Ctrl + Enter</strong> para consultar o KuzuDB em tempo real.</div>
        </div>
      </div>
    </section>
  </div>

  <!-- WORKSPACE 2 & 3: UNIFIED OFFICIAL SCHEMA & REAL INSTANCES (HAL-FIRST + PROVENANCE) -->
  <div id="wsDiagram" class="workspace-pane">
    <div class="schema-shell">
      <div class="schema-subbar">
        <div class="proj-bar" id="instanceProjBar"></div>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-HAL">HAL</span> Base + Domínios</span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-OALEX">OALEX</span> Call for Project + PI</span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-OAIRE">OAIRE</span> Project</span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-ROR">ROR</span> Organizações</span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-SCANR">SCANR</span> Patentes/SIREN</span>
        <div class="spacer"></div>
        <span id="diagramSummaryPill" style="font-size:11px;color:var(--text-secondary);"></span>
      </div>

      <div class="schema-body">
        <div class="svg-stage" id="diagramCanvasWrap">
          <svg id="diagramSvg" style="width:100%;height:100%;display:block;overflow:visible;">
            <defs>
              <marker id="da-arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#94a3b8" />
              </marker>
              <marker id="da-sub" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#08090a" stroke="#cbd5e1" stroke-width="1.3" />
              </marker>
            </defs>
            <g id="diagramViewport"><g id="diagramEdges"></g><g id="diagramNodes"></g></g>
          </svg>
          <div class="svg-zoom">
            <button class="btn ghost" id="dZoomOut" style="padding:2px 8px;">−</button>
            <span id="dZoomPct" style="font-size:11px;color:var(--text-secondary);min-width:40px;text-align:center;line-height:22px;font-variant-numeric:tabular-nums;">100%</span>
            <button class="btn ghost" id="dZoomIn" style="padding:2px 8px;">+</button>
            <button class="btn ghost" id="dZoomReset" style="padding:2px 8px;">Fit</button>
          </div>
        </div>
        <aside class="right-inspector" id="diagramInspector" style="width:350px;min-width:350px;"></aside>
      </div>
    </div>
  </div>
</div>

<!-- RIGHT SIDEBAR: DEDICATED NODE INSPECTOR ONLY -->
<aside class="right-inspector" id="rightInspector">
  <div class="insp-top">
    <span data-i18n="node_properties">Propriedades do Nó</span>
    <span class="count-tag" id="inspSourceTag"></span>
  </div>
  <div id="inspectorContent" style="display:flex;flex-direction:column;flex:1;overflow:hidden;"></div>
</aside>

<script>
const RAW_GRAPH = __GRAPH_DATA_JSON__;
const PRESET_QUERIES = __PRESETS_JSON__;
const DIAGRAMS_DATA = __DIAGRAMS_JSON__;

// Minimalist matte Linear palette — 1-to-1 with every exact class in Graph.png
const COLORS = {
  Project:         { color: "#5e6ad2", size: 9.0 },
  CallForProject:  { color: "#c084fc", size: 7.0 },
  Publication:     { color: "#f87171", size: 7.0 },
  JournalArticle:  { color: "#fb7185", size: 7.2 },
  ConferencePaper: { color: "#e5484d", size: 7.0 },
  BookChapter:     { color: "#fda4af", size: 6.8 },
  Journal:         { color: "#d4d4d8", size: 5.5 },
  Conference:      { color: "#a1a1aa", size: 5.5 },
  Book:            { color: "#71717a", size: 5.5 },
  Patent:          { color: "#4ade80", size: 6.5 },
  Organization:    { color: "#fb923c", size: 7.0 },
  University:      { color: "#f97316", size: 7.6 },
  Company:         { color: "#ea580c", size: 7.0 },
  FundingAgency:   { color: "#f59e0b", size: 7.4 },
  Laboratory:      { color: "#65a30d", size: 7.2 },
  Person:          { color: "#14b8a6", size: 6.2 },
  Author:          { color: "#2dd4bf", size: 6.4 },
  Affiliation:     { color: "#52525b", size: 3.0 },
  Domain:          { color: "#818cf8", size: 4.8 }
};

// ==================== I18N (PT-BR / FR / EN) ====================
const I18N = {
  pt: {
    workspace: "Workspace",
    tab_graph_full: "Grafo 3D (UTC)",
    tab_official: "Esquema Oficial",
    tab_instances: "Instâncias Reais",
    tab_graph: "Grafo 3D",
    view_3d: "Visualização 3D",
    clean_view: "Visão Limpa",
    no_aff: "sem Aff",
    full_graph: "Grafo Completo",
    classes_filter: "Classes (ocultar / mostrar)",
    individual_nodes: "Nós Individuais",
    restore: "Restaurar",
    search_node: "Buscar nó + Enter...",
    filter_node: "Filtrar nó individual...",
    labels_3d: "Rótulos 3D",
    center: "Centralizar",
    cypher_console: "Console Cypher",
    inspector: "Inspetor",
    canvas_hint: "Arraste: girar 3D • Scroll: zoom • Clique no nó: inspecionar à direita",
    cypher_dock_title: "Console Cypher (KuzuDB)",
    cypher_ready: "Pronto — selecione uma consulta ou escreva Cypher",
    cypher_running: "Executando no KuzuDB...",
    cypher_offline: "Servidor offline — rode: uv run python -m src.api.server",
    hide: "Ocultar",
    run: "Executar",
    filter_3d: "Filtrar grafo 3D",
    clear_filter: "Limpar filtro",
    cypher_empty: "Clique em uma consulta pronta à esquerda ou pressione <strong>Ctrl + Enter</strong> para consultar o KuzuDB em tempo real.",
    no_results: "Nenhum resultado retornado.",
    schema_diagram: "Diagrama (19 Classes)",
    schema_matrix: "Matriz de Traçabilidade",
    schema_apis: "APIs Autoritativas",
    all: "Todas",
    single_source_rule: "Fonte única autoritativa por classe",
    focus_selected_rels: "Focar só relações da classe",
    search_matrix: "Buscar classe, atributo ou campo JSON...",
    col_class: "Classe (Tabela KuzuDB)",
    col_attr: "Atributo",
    col_type: "Tipo",
    col_source: "Fonte Única",
    col_path: "Caminho Oficial na API",
    col_notes: "Notas",
    node_properties: "Propriedades do Nó",
    source_lbl: "Fonte",
    hide_node: "Ocultar nó",
    show_node: "Mostrar nó",
    isolate_1hop: "Isolar 1-hop",
    kuzu_attrs: "Atributos no KuzuDB",
    connections: "Conexões",
    click_node_hint: "Clique em qualquer nó no grafo 3D para inspecionar suas propriedades.",
    nodes_word: "nós",
    edges_word: "arestas",
    rows_word: "linha(s)",
    attrs_word: "atributos",
    class_schema: "Schema da Classe",
    typed_rel: "Relação Tipada",
    signature: "Assinatura",
    api_origin: "Origem na API",
    relations: "Relações",
    official_docs: "Documentação oficial ↗"
  },
  fr: {
    workspace: "Espace de travail",
    tab_graph_full: "Graphe 3D (UTC)",
    tab_official: "Schéma Officiel",
    tab_instances: "Instances Réelles",
    tab_graph: "Graphe 3D",
    view_3d: "Vue 3D",
    clean_view: "Vue épurée",
    no_aff: "sans Aff",
    full_graph: "Graphe complet",
    classes_filter: "Classes (masquer / afficher)",
    individual_nodes: "Nœuds individuels",
    restore: "Restaurer",
    search_node: "Rechercher un nœud + Entrée...",
    filter_node: "Filtrer un nœud...",
    labels_3d: "Étiquettes 3D",
    center: "Centrer",
    cypher_console: "Console Cypher",
    inspector: "Inspecteur",
    canvas_hint: "Glisser : pivoter 3D • Molette : zoom • Cliquer sur un nœud : inspecter à droite",
    cypher_dock_title: "Console Cypher (KuzuDB)",
    cypher_ready: "Prêt — sélectionnez une requête ou écrivez du Cypher",
    cypher_running: "Exécution dans KuzuDB...",
    cypher_offline: "Serveur hors ligne — lancez : uv run python -m src.api.server",
    hide: "Masquer",
    run: "Exécuter",
    filter_3d: "Filtrer le graphe 3D",
    clear_filter: "Effacer le filtre",
    cypher_empty: "Cliquez sur une requête prête à gauche ou appuyez sur <strong>Ctrl + Entrée</strong> pour interroger KuzuDB en temps réel.",
    no_results: "Aucun résultat retourné.",
    schema_diagram: "Diagramme (19 Classes)",
    schema_matrix: "Matrice de Traçabilité",
    schema_apis: "APIs Autoritaires",
    all: "Toutes",
    single_source_rule: "Source unique autoritaire par classe",
    focus_selected_rels: "Focus sur la classe sélectionnée",
    search_matrix: "Rechercher classe, attribut ou champ JSON...",
    col_class: "Classe (Table KuzuDB)",
    col_attr: "Attribut",
    col_type: "Type",
    col_source: "Source Unique",
    col_path: "Chemin Officiel API",
    col_notes: "Notes",
    node_properties: "Propriétés du Nœud",
    source_lbl: "Source",
    hide_node: "Masquer le nœud",
    show_node: "Afficher le nœud",
    isolate_1hop: "Isoler 1-hop",
    kuzu_attrs: "Attributs dans KuzuDB",
    connections: "Connexions",
    click_node_hint: "Cliquez sur un nœud dans le graphe 3D pour inspecter ses propriétés.",
    nodes_word: "nœuds",
    edges_word: "arêtes",
    rows_word: "ligne(s)",
    attrs_word: "attributs",
    class_schema: "Schéma de Classe",
    typed_rel: "Relation Typée",
    signature: "Signature",
    api_origin: "Origine API",
    relations: "Relations",
    official_docs: "Documentation officielle ↗"
  },
  en: {
    workspace: "Workspace",
    tab_graph_full: "3D Graph (UTC)",
    tab_official: "Official Schema",
    tab_instances: "Real Instances",
    tab_graph: "3D Graph",
    view_3d: "3D View",
    clean_view: "Clean View",
    no_aff: "no Aff",
    full_graph: "Full Graph",
    classes_filter: "Classes (hide / show)",
    individual_nodes: "Individual Nodes",
    restore: "Restore",
    search_node: "Search node + Enter...",
    filter_node: "Filter individual node...",
    labels_3d: "3D Labels",
    center: "Center",
    cypher_console: "Cypher Console",
    inspector: "Inspector",
    canvas_hint: "Drag: orbit 3D • Scroll: zoom • Click node: inspect on the right",
    cypher_dock_title: "Cypher Console (KuzuDB)",
    cypher_ready: "Ready — pick a preset query or write Cypher",
    cypher_running: "Running on KuzuDB...",
    cypher_offline: "Server offline — run: uv run python -m src.api.server",
    hide: "Hide",
    run: "Run",
    filter_3d: "Filter 3D graph",
    clear_filter: "Clear filter",
    cypher_empty: "Click a preset query on the left or press <strong>Ctrl + Enter</strong> to query KuzuDB live.",
    no_results: "No rows returned.",
    schema_diagram: "Diagram (19 Classes)",
    schema_matrix: "Traceability Matrix",
    schema_apis: "Authoritative APIs",
    all: "All",
    single_source_rule: "Single authoritative API per class",
    focus_selected_rels: "Focus selected class relations",
    search_matrix: "Search class, attribute, or JSON path...",
    col_class: "Class (KuzuDB Table)",
    col_attr: "Attribute",
    col_type: "Type",
    col_source: "Single Source",
    col_path: "Official API Path",
    col_notes: "Notes",
    node_properties: "Node Properties",
    source_lbl: "Source",
    hide_node: "Hide node",
    show_node: "Show node",
    isolate_1hop: "Isolate 1-hop",
    kuzu_attrs: "KuzuDB Attributes",
    connections: "Connections",
    click_node_hint: "Click any node in the 3D graph to inspect its properties.",
    nodes_word: "nodes",
    edges_word: "edges",
    rows_word: "row(s)",
    attrs_word: "attributes",
    class_schema: "Class Schema",
    typed_rel: "Typed Relation",
    signature: "Signature",
    api_origin: "API Origin",
    relations: "Relations",
    official_docs: "Official documentation ↗"
  }
};

let currentLang = localStorage.getItem("hybrid_rkg_lang") || "pt";
if (!I18N[currentLang]) currentLang = "pt";
const t = (key) => (I18N[currentLang] && I18N[currentLang][key]) || I18N.pt[key] || key;

function presetTitle(p) {
  if (currentLang === "fr" && p.title_fr) return p.title_fr;
  if (currentLang === "en" && p.title_en) return p.title_en;
  return p.title;
}
function presetDesc(p) {
  if (currentLang === "fr" && p.desc_fr) return p.desc_fr;
  if (currentLang === "en" && p.desc_en) return p.desc_en;
  return p.desc;
}

function applyLanguage(lang) {
  currentLang = lang;
  localStorage.setItem("hybrid_rkg_lang", lang);
  document.documentElement.lang = lang === "pt" ? "pt-BR" : lang;
  document.querySelectorAll("#langSwitcher [data-lang]").forEach(b =>
    b.classList.toggle("active", b.dataset.lang === lang)
  );
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const key = el.dataset.i18n;
    if (key === "cypher_empty") el.innerHTML = t(key);
    else el.textContent = t(key);
  });
  document.getElementById("searchInput").placeholder = t("search_node");
  document.getElementById("listSearch").placeholder = t("filter_node");
  document.getElementById("toggleLabelsBtn").textContent = `${t("labels_3d")}: ${show3DLabels ? "ON" : "OFF"}`;
  const st = document.getElementById("cypherStatus");
  if (!st.classList.contains("ok") && !st.classList.contains("err")) {
    st.textContent = t("cypher_ready");
  }
  const data = Graph.graphData();
  document.getElementById("statsPill").textContent = `${data.nodes.length} ${t("nodes_word")} · ${data.links.length} ${t("edges_word")}`;
  renderPresetButtons();
  renderInspector();
}

document.querySelectorAll("#langSwitcher [data-lang]").forEach(btn => {
  btn.onclick = () => applyLanguage(btn.dataset.lang);
});

// State
const activeTypes = new Set(Object.keys(COLORS));
activeTypes.delete("Affiliation");
const hiddenNodeIds = new Set();
let show3DLabels = true;
let selectedNode = RAW_GRAPH.nodes.find(n => n.table === "Project") || RAW_GRAPH.nodes[0];

const rawNodeById = new Map(RAW_GRAPH.nodes.map(n => [n.id, n]));
const meshRegistry = new Map();
document.getElementById("totalNodesCount").textContent = RAW_GRAPH.nodes.length;

let activeScope = "joelle"; // "joelle" | "toicar" | "all"
let currentVisibleCount = 0;

function computeScopeIds(mode) {
  if (mode === "all") return null;
  const keep = new Set();
  const adj = new Map();
  RAW_GRAPH.edges.forEach(e => {
    if (!adj.has(e.source)) adj.set(e.source, []);
    if (!adj.has(e.target)) adj.set(e.target, []);
    adj.get(e.source).push(e.target);
    adj.get(e.target).push(e.source);
  });
  // Always keep Projects, CallForProjects, and ROR Organizations
  RAW_GRAPH.nodes.forEach(n => {
    if (["Project", "CallForProject", "University", "Laboratory", "FundingAgency", "Company"].includes(n.table)) {
      if (mode === "toicar" && (n.table === "Project" || n.table === "CallForProject") && !n.id.includes("ANR-21-CE33-0012")) return;
      keep.add(n.id);
    }
  });
  const seedPubs = new Set();
  if (mode === "toicar") {
    (adj.get("project:ANR-21-CE33-0012") || []).forEach(id => {
      const n = rawNodeById.get(id);
      if (n && ["JournalArticle", "ConferencePaper", "BookChapter", "Publication"].includes(n.table)) seedPubs.add(id);
    });
  } else {
    // Joelle Al Hage across ALL 3 projects: her publications + coauthors + containers + domains + affiliations
    const joelleNodes = RAW_GRAPH.nodes.filter(n => n.table === "Author" && (n.label || "").toLowerCase().includes("al hage"));
    joelleNodes.forEach(jn => {
      keep.add(jn.id);
      (adj.get(jn.id) || []).forEach(id => {
        const n = rawNodeById.get(id);
        if (n && ["JournalArticle", "ConferencePaper", "BookChapter", "Publication"].includes(n.table)) seedPubs.add(id);
      });
    });
  }
  seedPubs.forEach(pid => {
    keep.add(pid);
    (adj.get(pid) || []).forEach(nb => {
      keep.add(nb);
      const n = rawNodeById.get(nb);
      if (n && n.table === "Domain") {
        (adj.get(nb) || []).forEach(pdom => {
          const dn = rawNodeById.get(pdom);
          if (dn && dn.table === "Domain") keep.add(pdom);
        });
      }
    });
  });
  return keep;
}

const SCOPE_CACHE = {
  joelle: computeScopeIds("joelle"),
  toicar: computeScopeIds("toicar"),
  all: null
};

function isNodeVisible(node) {
  const scopeSet = SCOPE_CACHE[activeScope];
  if (scopeSet && !scopeSet.has(node.id)) return false;
  return activeTypes.has(node.table) && !hiddenNodeIds.has(node.id);
}

function getFilteredData() {
  const nodes = RAW_GRAPH.nodes.filter(isNodeVisible).map(n => ({ ...n }));
  currentVisibleCount = nodes.length;
  const visIds = new Set(nodes.map(n => n.id));
  const links = RAW_GRAPH.edges
    .filter(e => visIds.has(e.source) && visIds.has(e.target))
    .map(e => ({ ...e }));
  return { nodes, links };
}

const SHARED_SPHERE_GEOM = new THREE.SphereGeometry(1, 14, 14);
const SHARED_RING_GEOM = new THREE.RingGeometry(1.22, 1.38, 24);
const MAJOR_LABEL_TYPES = new Set(["Project", "CallForProject", "University", "Laboratory", "FundingAgency"]);

function buildNodeMesh(n) {
  const style = COLORS[n.table] || { color: "#a1a1aa", size: 5.5 };
  const isSel = selectedNode && n.id === selectedNode.id;
  const group = new THREE.Group();

  const mat = new THREE.MeshStandardMaterial({
    color: isSel ? "#f7f8f8" : style.color,
    roughness: 0.65,
    metalness: 0.06
  });
  const sphere = new THREE.Mesh(SHARED_SPHERE_GEOM, mat);
  sphere.scale.setScalar(style.size);
  group.add(sphere);

  const ringMat = new THREE.MeshBasicMaterial({
    color: "#f7f8f8",
    side: THREE.DoubleSide,
    transparent: true,
    opacity: isSel ? 0.85 : 0.0
  });
  const ring = new THREE.Mesh(SHARED_RING_GEOM, ringMat);
  ring.scale.setScalar(style.size);
  group.add(ring);

  let labelSprite = null;
  const allowLabel = show3DLabels && n.table !== "Affiliation" && (currentVisibleCount <= 120 || MAJOR_LABEL_TYPES.has(n.table));
  if (allowLabel) {
    labelSprite = new SpriteText(n.label);
    labelSprite.color = isSel ? "#ffffff" : "#d4d4d8";
    labelSprite.textHeight = n.table === "Project" ? 3.5 : 2.3;
    labelSprite.fontFace = "Inter, -apple-system, Segoe UI, sans-serif";
    labelSprite.fontWeight = (n.table === "Project" || isSel) ? "600" : "400";
    labelSprite.backgroundColor = "rgba(8, 9, 10, 0.82)";
    labelSprite.borderColor = isSel ? "rgba(255, 255, 255, 0.45)" : "rgba(255, 255, 255, 0.1)";
    labelSprite.borderWidth = 0.25;
    labelSprite.borderRadius = 2;
    labelSprite.padding = [1.0, 2.0];
    labelSprite.position.y = style.size + 3.8;
    group.add(labelSprite);
  }

  meshRegistry.set(n.id, { sphere, ring, labelSprite, baseColor: style.color });
  return group;
}

const container = document.getElementById("graph3d");
const Graph = ForceGraph3D({ antialias: true })(container)
  .backgroundColor("#08090a")
  .showNavInfo(false)
  .nodeThreeObject(buildNodeMesh)
  .nodeLabel(n => `
    <div style="background:#16171a;border:1px solid rgba(255,255,255,0.14);padding:6px 9px;border-radius:6px;font-size:12px;color:#f7f8f8;">
      <strong style="color:${(COLORS[n.table]||{color:'#fff'}).color};font-size:10px;text-transform:uppercase;letter-spacing:0.06em;">${n.table}</strong><br/>
      ${n.props.title || n.props.name || n.props.full_name || n.label}
    </div>
  `)
  .linkCurvature(0.08)
  .linkColor(l => {
    const sid = typeof l.source === "object" ? l.source.id : l.source;
    const tid = typeof l.target === "object" ? l.target.id : l.target;
    if (selectedNode && (sid === selectedNode.id || tid === selectedNode.id)) return "#8f9bff";
    return "rgba(255, 255, 255, 0.14)";
  })
  .linkWidth(l => {
    const sid = typeof l.source === "object" ? l.source.id : l.source;
    const tid = typeof l.target === "object" ? l.target.id : l.target;
    return (selectedNode && (sid === selectedNode.id || tid === selectedNode.id)) ? 1.4 : 0.45;
  })
  .linkOpacity(0.8)
  .linkDirectionalArrowLength(2.6)
  .linkDirectionalArrowRelPos(1)
  .linkLabel(l => `<span style="background:#16171a;border:1px solid rgba(255,255,255,0.14);padding:3px 7px;border-radius:5px;font-size:11px;color:#c4cbff;">:${l.rel}</span>`)
  .warmupTicks(120)
  .cooldownTicks(0)
  .onNodeDragEnd(node => { node.fx = node.x; node.fy = node.y; node.fz = node.z; })
  .onNodeClick(node => {
    selectedNode = rawNodeById.get(node.id) || node;
    refreshVisualsInPlace();
    renderInspector();
  });

const scene = Graph.scene();
scene.add(new THREE.AmbientLight(0xffffff, 0.9));
const keyLight = new THREE.DirectionalLight(0xffffff, 0.65);
keyLight.position.set(100, 150, 140);
scene.add(keyLight);

Graph.d3Force("charge").strength(-115);
Graph.d3Force("link").distance(l => {
  const s = typeof l.source === "object" ? l.source.table : "";
  const t = typeof l.target === "object" ? l.target.table : "";
  return (s === "Affiliation" || t === "Affiliation") ? 34 : 54;
});

function flyToNode(node) {
  if (node.x === undefined) return;
  const dist = 105;
  const ratio = 1 + dist / (Math.hypot(node.x, node.y, node.z) || 1);
  Graph.cameraPosition(
    { x: node.x * ratio, y: node.y * ratio, z: node.z * ratio },
    { x: node.x, y: node.y, z: node.z },
    600
  );
}

function refreshVisualsInPlace() {
  meshRegistry.forEach((entry, id) => {
    const isSel = selectedNode && id === selectedNode.id;
    entry.sphere.material.color.set(isSel ? "#f7f8f8" : entry.baseColor);
    entry.ring.material.opacity = isSel ? 0.85 : 0.0;
    if (entry.labelSprite) entry.labelSprite.color = isSel ? "#ffffff" : "#d4d4d8";
  });
  Graph.linkColor(Graph.linkColor()).linkWidth(Graph.linkWidth());
}

function rebuildGraph() {
  meshRegistry.clear();
  const data = getFilteredData();
  Graph.warmupTicks(data.nodes.length > 250 ? 25 : 90);
  Graph.graphData(data);
  document.getElementById("statsPill").textContent = `${data.nodes.length} ${t("nodes_word")} · ${data.links.length} ${t("edges_word")}`;
  renderTypeList();
  renderNodesChecklist();
  renderInspector();
}

// Left Rail: Types list
const countsByType = {};
RAW_GRAPH.nodes.forEach(n => { countsByType[n.table] = (countsByType[n.table] || 0) + 1; });

function renderTypeList() {
  const el = document.getElementById("typeList");
  el.innerHTML = "";
  Object.keys(COLORS).forEach(tbl => {
    if (!countsByType[tbl]) return;
    const item = document.createElement("div");
    item.className = `nav-item${activeTypes.has(tbl) ? "" : " off"}`;
    item.innerHTML = `
      <span class="nav-left"><span class="dot" style="background:${COLORS[tbl].color}"></span><span class="txt">${tbl}</span></span>
      <span class="count-tag">${countsByType[tbl]}</span>
    `;
    item.onclick = () => {
      if (activeTypes.has(tbl)) activeTypes.delete(tbl);
      else activeTypes.add(tbl);
      rebuildGraph();
      setTimeout(() => Graph.zoomToFit(500, 35), 200);
    };
    el.appendChild(item);
  });
}

// Left Rail: Individual nodes checklist (capped at 80 DOM rows to keep UI instant)
function renderNodesChecklist() {
  const q = (document.getElementById("listSearch").value || "").trim().toLowerCase();
  const el = document.getElementById("nodesChecklist");
  const scopeSet = SCOPE_CACHE[activeScope];
  const base = scopeSet ? RAW_GRAPH.nodes.filter(n => scopeSet.has(n.id)) : RAW_GRAPH.nodes;
  const filtered = base
    .filter(n => !q || n.label.toLowerCase().includes(q) || n.table.toLowerCase().includes(q))
    .sort((a, b) => a.table.localeCompare(b.table) || a.label.localeCompare(b.label));
  const slice = filtered.slice(0, 80);
  const rowsHtml = slice.map(n => {
    const vis = isNodeVisible(n);
    const color = (COLORS[n.table] || { color: "#a1a1aa" }).color;
    const safeId = n.id.replace(/'/g, "\\'");
    return `
      <div class="node-mini-row">
        <input type="checkbox" ${vis ? "checked" : ""} onchange="setNodeVisibility('${safeId}', this.checked)" />
        <span class="dot" style="background:${color}"></span>
        <span class="node-mini-lbl ${vis ? "" : "hidden-lbl"}" onclick="selectAndFocus('${safeId}')" title="${n.label} (${n.table})">${n.label}</span>
      </div>
    `;
  }).join("");
  const extra = filtered.length > 80
    ? `<div style="padding:6px 8px;font-size:10.5px;color:var(--text-muted);">Mostrando 80 de ${filtered.length} — use a busca acima</div>`
    : "";
  el.innerHTML = rowsHtml + extra;
}

// Right Sidebar: Dedicated Node Inspector ONLY
function renderInspector() {
  const el = document.getElementById("inspectorContent");
  const srcTag = document.getElementById("inspSourceTag");
  if (!selectedNode) {
    srcTag.textContent = "";
    el.innerHTML = `<div class="empty-state">${t("click_node_hint")}</div>`;
    return;
  }
  const n = selectedNode;
  const style = COLORS[n.table] || { color: "#a1a1aa" };
  const isHidden = hiddenNodeIds.has(n.id);
  srcTag.textContent = n.source ? `${t("source_lbl")}: ${n.source}` : "";

  const propRows = Object.entries(n.props)
    .filter(([, v]) => v !== "" && v !== null && v !== undefined)
    .map(([k, v]) => `<div class="kv-row"><div class="kv-k">${k}</div><div class="kv-v">${String(v)}</div></div>`)
    .join("");

  const rels = RAW_GRAPH.edges.filter(e => e.source === n.id || e.target === n.id);
  const relRows = rels.map(e => {
    const isOut = e.source === n.id;
    const other = rawNodeById.get(isOut ? e.target : e.source);
    if (!other) return "";
    const arrow = isOut ? `→` : `←`;
    return `
      <div class="edge-card" onclick="selectAndFocus('${other.id.replace(/'/g, "\\'")}')">
        <div><span class="rel-code">${arrow} :${e.rel}</span></div>
        <div style="margin-top:2px;"><strong>${other.label}</strong> <span style="color:var(--text-muted)">(${other.table})</span></div>
      </div>
    `;
  }).join("");

  el.innerHTML = `
    <div class="insp-hero">
      <div class="insp-class"><span class="dot" style="background:${style.color}"></span>${n.table}</div>
      <div class="insp-title">${n.props.title || n.props.name || n.props.full_name || n.label}</div>
      <div class="insp-actions">
        <button class="btn ${isHidden ? 'primary' : 'danger'}" onclick="toggleSingleNode('${n.id.replace(/'/g, "\\'")}')">
          ${isHidden ? t("show_node") : t("hide_node")}
        </button>
        <button class="btn" onclick="isolateNeighborhood('${n.id.replace(/'/g, "\\'")}')">${t("isolate_1hop")}</button>
      </div>
    </div>
    <div class="insp-scroll">
      <div class="sec-label">${t("kuzu_attrs")}</div>
      <div class="kv-list">${propRows}</div>
      <div class="sec-label">${t("connections")} (${rels.length})</div>
      ${relRows}
    </div>
  `;
}

window.toggleSingleNode = (id) => {
  if (hiddenNodeIds.has(id)) hiddenNodeIds.delete(id);
  else hiddenNodeIds.add(id);
  rebuildGraph();
};
window.setNodeVisibility = (id, visible) => {
  const n = rawNodeById.get(id);
  if (!n) return;
  if (visible) { activeTypes.add(n.table); hiddenNodeIds.delete(id); }
  else hiddenNodeIds.add(id);
  rebuildGraph();
};
window.isolateNeighborhood = (id) => {
  const keep = new Set([id]);
  RAW_GRAPH.edges.forEach(e => {
    if (e.source === id) keep.add(e.target);
    if (e.target === id) keep.add(e.source);
  });
  Object.keys(COLORS).forEach(t => activeTypes.add(t));
  hiddenNodeIds.clear();
  RAW_GRAPH.nodes.forEach(n => { if (!keep.has(n.id)) hiddenNodeIds.add(n.id); });
  rebuildGraph();
  setTimeout(() => Graph.zoomToFit(550, 40), 250);
};
window.selectAndFocus = (id) => {
  const raw = rawNodeById.get(id);
  if (!raw) return;
  selectedNode = raw;
  if (!isNodeVisible(raw)) {
    activeTypes.add(raw.table);
    hiddenNodeIds.delete(id);
    rebuildGraph();
  } else {
    refreshVisualsInPlace();
    renderInspector();
  }
  const liveNode = Graph.graphData().nodes.find(x => x.id === id);
  if (liveNode) flyToNode(liveNode);
};

// Dedicated Bottom Cypher Console
let activePresetIdx = 0;
let runCypherQueryFn = null;

function renderPresetButtons() {
  const grid = document.getElementById("presetGrid");
  const input = document.getElementById("cypherInput");
  grid.innerHTML = "";
  PRESET_QUERIES.forEach((p, idx) => {
    const btn = document.createElement("button");
    btn.className = `preset-item${idx === activePresetIdx ? " active" : ""}`;
    btn.innerHTML = `<strong>${presetTitle(p)}</strong><span>${presetDesc(p)}</span>`;
    btn.onclick = () => {
      activePresetIdx = idx;
      renderPresetButtons();
      input.value = p.query;
      if (runCypherQueryFn) runCypherQueryFn();
    };
    grid.appendChild(btn);
  });
}

function initCypherDock() {
  const input = document.getElementById("cypherInput");
  const statusEl = document.getElementById("cypherStatus");
  const resultsEl = document.getElementById("cypherResults");

  if (PRESET_QUERIES.length > 0) input.value = PRESET_QUERIES[0].query;
  renderPresetButtons();

  async function runCypherQuery() {
    const query = input.value.trim();
    if (!query) return;
    statusEl.className = "dock-status";
    statusEl.textContent = t("cypher_running");

    const apiUrl = window.location.protocol === "file:" ? "http://127.0.0.1:8000/api/cypher" : "/api/cypher";
    try {
      const resp = await fetch(apiUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query })
      });
      const data = await resp.json();
      if (!resp.ok) {
        statusEl.className = "dock-status err";
        statusEl.textContent = `Erro: ${data.error || "Cypher Error"}`;
        resultsEl.innerHTML = `<div class="empty-state" style="color:var(--danger)">${data.error || "Error"}</div>`;
        return;
      }
      const matched = data.matched_node_ids || [];
      statusEl.className = "dock-status ok";
      statusEl.textContent = `${data.row_count} ${t("rows_word")} · ${matched.length} ${t("nodes_word")} · ${data.execution_ms} ms`;

      if (!data.rows || data.rows.length === 0) {
        resultsEl.innerHTML = `<div class="empty-state">${t("no_results")}</div>`;
      } else {
        const cols = data.columns || [];
        const thead = `<thead><tr>${cols.map(c => `<th>${c}</th>`).join("")}</tr></thead>`;
        const tbody = `<tbody>${data.rows.map(r => `<tr>${cols.map(c => {
          const v = r[c];
          return `<td>${(v !== null && typeof v === "object") ? JSON.stringify(v) : String(v ?? "")}</td>`;
        }).join("")}</tr>`).join("")}</tbody>`;
        resultsEl.innerHTML = `<table class="res-table">${thead}${tbody}</table>`;
      }

      if (document.getElementById("filterGraphByCypher").checked && matched.length > 0) {
        activeScope = "all";
        const keep = new Set(matched);
        Object.keys(COLORS).forEach(tKey => activeTypes.add(tKey));
        hiddenNodeIds.clear();
        RAW_GRAPH.nodes.forEach(n => { if (!keep.has(n.id)) hiddenNodeIds.add(n.id); });
        selectedNode = rawNodeById.get(matched[0]) || selectedNode;
        rebuildGraph();
        setTimeout(() => Graph.zoomToFit(500, 40), 200);
      }
    } catch (err) {
      statusEl.className = "dock-status err";
      statusEl.textContent = t("cypher_offline");
    }
  }
  runCypherQueryFn = runCypherQuery;

  document.getElementById("runCypherBtn").onclick = runCypherQuery;
  document.getElementById("clearCypherFilterBtn").onclick = () => {
    setScopePreset("scopeJoelleBtn", "joelle", false);
  };
  input.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); runCypherQuery(); }
  });
}

// Dock & Inspector Toggles + Resize
function handleResize() {
  Graph.width(container.clientWidth).height(container.clientHeight);
}
window.addEventListener("resize", handleResize);

function toggleCypherDock() {
  const dock = document.getElementById("cypherDock");
  const btn = document.getElementById("toggleCypherDockBtn");
  dock.classList.toggle("collapsed");
  btn.classList.toggle("active-toggle", !dock.classList.contains("collapsed"));
  setTimeout(handleResize, 180);
}
document.getElementById("toggleCypherDockBtn").onclick = toggleCypherDock;
document.getElementById("closeDockBtn").onclick = toggleCypherDock;

document.getElementById("toggleInspectorBtn").onclick = () => {
  document.getElementById("rightInspector").classList.toggle("collapsed");
  setTimeout(handleResize, 60);
};

window.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "j") {
    e.preventDefault();
    toggleCypherDock();
  }
});

// Left Rail Scope Presets & Search
function setScopePreset(btnId, scope, includeAff) {
  ["scopeJoelleBtn", "scopeToicarBtn", "presetCleanBtn", "presetAllBtn"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.toggle("active", id === btnId);
  });
  activeScope = scope;
  Object.keys(COLORS).forEach(t => activeTypes.add(t));
  if (!includeAff) activeTypes.delete("Affiliation");
  hiddenNodeIds.clear();
  rebuildGraph();
  setTimeout(() => Graph.zoomToFit(500, 35), 180);
}
document.getElementById("scopeJoelleBtn").onclick = () => setScopePreset("scopeJoelleBtn", "joelle", false);
document.getElementById("scopeToicarBtn").onclick = () => setScopePreset("scopeToicarBtn", "toicar", false);
document.getElementById("presetCleanBtn").onclick = () => setScopePreset("presetCleanBtn", "all", false);
document.getElementById("presetAllBtn").onclick = () => setScopePreset("presetAllBtn", "all", true);
document.getElementById("showAllNodesBtn").onclick = () => {
  Object.keys(COLORS).forEach(t => activeTypes.add(t));
  hiddenNodeIds.clear();
  rebuildGraph();
};
document.getElementById("toggleLabelsBtn").onclick = (e) => {
  show3DLabels = !show3DLabels;
  e.target.textContent = `${t("labels_3d")}: ${show3DLabels ? "ON" : "OFF"}`;
  Graph.nodeThreeObject(buildNodeMesh);
};
document.getElementById("resetCamBtn").onclick = () => Graph.zoomToFit(550, 35);
document.getElementById("searchInput").addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  const q = e.target.value.trim().toLowerCase();
  if (!q) return;
  const match = RAW_GRAPH.nodes.find(n =>
    n.label.toLowerCase().includes(q) || JSON.stringify(n.props).toLowerCase().includes(q)
  );
  if (match) selectAndFocus(match.id);
});
document.getElementById("listSearch").addEventListener("input", renderNodesChecklist);

// ==================== WORKSPACE SWITCHER & UNIFIED OFFICIAL / INSTANCES VIEWER ====================
const SRC_COLOR = { HAL: "#ca8a04", OALEX: "#7c3aed", OAIRE: "#2563eb", ROR: "#ea580c", SCANR: "#16a34a" };
const dSvg = document.getElementById("diagramSvg");
const dViewport = document.getElementById("diagramViewport");
const dWrap = document.getElementById("diagramCanvasWrap");
const dEdgesLayer = document.getElementById("diagramEdges");
const dNodesLayer = document.getElementById("diagramNodes");
const dInspector = document.getElementById("diagramInspector");

let activeWorkspace = "wsGraph";
let activeProjIdx = 0;
let dSelectedId = null;
let dHoveredId = null;
let dPanX = 0, dPanY = 0, dScale = 1;
let dMaxX = 1660, dMaxY = 960;
let dPanning = false, dStartX = 0, dStartY = 0;
const dNodeEls = new Map();
const dEdgeEls = new Map();

document.getElementById("projCountBadge").textContent = String(
  (DIAGRAMS_DATA.projects || []).filter(p => p.reference !== "ALL_LINKED").length
);

function currentDiagramData() {
  if (activeWorkspace === "wsOfficial") return DIAGRAMS_DATA.official;
  const projs = DIAGRAMS_DATA.projects || [];
  return projs[activeProjIdx] || DIAGRAMS_DATA.official;
}

function renderProjectButtons() {
  const bar = document.getElementById("instanceProjBar");
  const isInst = activeWorkspace === "wsInstances";
  bar.classList.toggle("visible", isInst);
  if (!isInst) return;
  const projs = DIAGRAMS_DATA.projects || [];
  bar.innerHTML = projs.map((p, idx) => `
    <button class="src-chip ${idx === activeProjIdx ? "active" : ""}" data-pidx="${idx}">
      <strong>${p.acronym}</strong> <span style="opacity:0.75;font-size:10.5px;">(${p.summary.publications_total} pubs)</span>
    </button>
  `).join("");
  bar.querySelectorAll("[data-pidx]").forEach(btn => {
    btn.onclick = () => {
      activeProjIdx = Number(btn.dataset.pidx);
      dSelectedId = null;
      dHoveredId = null;
      renderProjectButtons();
      renderUnifiedDiagram(true);
    };
  });
}

function updateDiagramHighlights() {
  const data = currentDiagramData();
  const focusId = dHoveredId;
  data.edges.forEach((e, idx) => {
    const g = dEdgeEls.get(idx);
    if (!g) return;
    const touches = !focusId || e.from === focusId || e.to === focusId;
    g.classList.toggle("dimmed", !touches);
  });
  data.nodes.forEach(n => {
    const g = dNodeEls.get(n.id);
    if (!g) return;
    const connected = !focusId || n.id === focusId ||
      data.edges.some(e => (e.from === focusId && e.to === n.id) || (e.to === focusId && e.from === n.id));
    g.classList.toggle("dimmed", !connected);
    g.classList.toggle("selected", n.id === dSelectedId);
  });
}

function renderDiagramInspector() {
  const data = currentDiagramData();
  const node = data.nodes.find(n => n.id === dSelectedId) || data.nodes[0];
  if (!node) { dInspector.innerHTML = ""; return; }
  const rels = data.edges.filter(e => e.from === node.id || e.to === node.id);
  dInspector.innerHTML = `
    <div class="insp-top"><span>${node.classLabel || "Classe"}</span><span class="count-tag">${activeWorkspace === "wsOfficial" ? "OFICIAL" : "REAL"}</span></div>
    <div class="insp-hero">
      <div class="insp-class">${node.id}</div>
      <div class="insp-title">${node.label}</div>
      <div style="font-size:12px;color:var(--text-secondary);margin-top:6px;line-height:1.45;">${node.desc || ""}</div>
    </div>
    <div class="insp-scroll">
      <div class="sec-label">Atributos &amp; Proveniência (${node.attrs.length})</div>
      <div class="kv-list">
        ${node.attrs.map(a => `
          <div class="kv-row">
            <div class="kv-k" style="display:flex;justify-content:space-between;align-items:center;">
              <span style="color:var(--text-primary);font-weight:600;">${a.k}</span>
              <span class="badge-src badge-${a.src}">${a.src}</span>
            </div>
            <div class="kv-v" style="margin-top:2px;">${a.v}</div>
            <div style="font-family:var(--font-mono);font-size:10px;color:#9ea8ff;margin-top:2px;">${a.api}</div>
          </div>
        `).join("")}
      </div>
      <div class="sec-label">Relações (${rels.length})</div>
      ${rels.map(r => `
        <div class="edge-card" onclick="selectDiagramNode('${r.from === node.id ? r.to : r.from}')">
          <span class="rel-code">${r.from === node.id ? "→" : "←"} [:${r.label}] ${r.from === node.id ? r.to : r.from}</span>
        </div>
      `).join("")}
    </div>
  `;
}

window.selectDiagramNode = (id) => {
  dSelectedId = id;
  updateDiagramHighlights();
  renderDiagramInspector();
};

function renderUnifiedDiagram(resetView = false) {
  const data = currentDiagramData();
  dEdgesLayer.innerHTML = "";
  dNodesLayer.innerHTML = "";
  dNodeEls.clear();
  dEdgeEls.clear();

  let maxX = 1660, maxY = 960;
  data.nodes.forEach(n => {
    if (n.x + n.w + 40 > maxX) maxX = n.x + n.w + 40;
    if (n.y + n.h + 50 > maxY) maxY = n.y + n.h + 50;
  });
  dMaxX = maxX;
  dMaxY = maxY;

  const pill = document.getElementById("diagramSummaryPill");
  if (activeWorkspace === "wsOfficial") {
    pill.textContent = `${data.nodes.length} classes · ${data.edges.length} relações · HAL-First + Call for Project`;
  } else if (data.summary) {
    const s = data.summary;
    const pubNote = s.publications < s.publications_total ? `${s.publications}/${s.publications_total} pubs (foco Joelle & PI)` : `${s.publications} pubs`;
    pill.textContent = `${data.acronym}: ${s.authors} pessoas · ${pubNote} · ${s.domains} domínios HAL · ${s.organizations} orgs ROR`;
  }

  data.edges.forEach((e, idx) => {
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("class", "d-edge");
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("d", e.path);
    p.setAttribute("stroke", e.sub ? "#94a3b8" : "#64748b");
    p.setAttribute("stroke-width", "1.35");
    if (e.sub) p.setAttribute("stroke-dasharray", "5,4");
    p.setAttribute("marker-end", e.sub ? "url(#da-sub)" : "url(#da-arr)");
    g.appendChild(p);

    const w = e.label.length * 5.6 + 10;
    const r = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    r.setAttribute("x", e.lx - w / 2); r.setAttribute("y", e.ly - 8);
    r.setAttribute("width", w); r.setAttribute("height", 16); r.setAttribute("rx", 4);
    r.setAttribute("fill", "#0b0c0e"); r.setAttribute("stroke", "rgba(255,255,255,0.14)");
    g.appendChild(r);

    const tx = document.createElementNS("http://www.w3.org/2000/svg", "text");
    tx.setAttribute("x", e.lx); tx.setAttribute("y", e.ly + 0.5);
    tx.setAttribute("text-anchor", "middle"); tx.setAttribute("dominant-baseline", "middle");
    tx.setAttribute("fill", "#e2e8f0"); tx.setAttribute("font-size", "9"); tx.setAttribute("font-weight", "600");
    tx.textContent = e.label;
    g.appendChild(tx);
    dEdgesLayer.appendChild(g);
    dEdgeEls.set(idx, g);
  });

  data.nodes.forEach(n => {
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("class", "d-node");
    g.onclick = (ev) => { ev.stopPropagation(); dSelectedId = n.id; updateDiagramHighlights(); renderDiagramInspector(); };
    g.onmouseenter = () => { dHoveredId = n.id; updateDiagramHighlights(); };
    g.onmouseleave = () => { dHoveredId = null; updateDiagramHighlights(); };

    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", n.x); rect.setAttribute("y", n.y);
    rect.setAttribute("width", n.w); rect.setAttribute("height", n.h);
    rect.setAttribute("rx", 8); rect.setAttribute("fill", "#111215");
    rect.setAttribute("stroke", n.stroke || "#5e6ad2"); rect.setAttribute("stroke-width", "1.5");
    rect.setAttribute("class", "box-rect");
    g.appendChild(rect);

    const hdr = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    hdr.setAttribute("x", n.x); hdr.setAttribute("y", n.y);
    hdr.setAttribute("width", n.w); hdr.setAttribute("height", 26); hdr.setAttribute("rx", 8);
    hdr.setAttribute("fill", "rgba(255,255,255,0.04)");
    g.appendChild(hdr);

    const ttl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    ttl.setAttribute("x", n.x + 10); ttl.setAttribute("y", n.y + 17);
    ttl.setAttribute("fill", "#f7f8f8"); ttl.setAttribute("font-size", "11"); ttl.setAttribute("font-weight", "700");
    ttl.textContent = n.label;
    g.appendChild(ttl);

    n.attrs.forEach((a, idx) => {
      const ay = n.y + 42 + idx * 17;
      const bg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      bg.setAttribute("x", n.x + 8); bg.setAttribute("y", ay - 9.5);
      bg.setAttribute("width", 34); bg.setAttribute("height", 12); bg.setAttribute("rx", 3);
      bg.setAttribute("fill", SRC_COLOR[a.src] || "#475569");
      g.appendChild(bg);

      const st = document.createElementNS("http://www.w3.org/2000/svg", "text");
      st.setAttribute("x", n.x + 25); st.setAttribute("y", ay - 3);
      st.setAttribute("text-anchor", "middle"); st.setAttribute("dominant-baseline", "middle");
      st.setAttribute("fill", "#fff"); st.setAttribute("font-size", "7.5"); st.setAttribute("font-weight", "700");
      st.textContent = a.src;
      g.appendChild(st);

      const kv = document.createElementNS("http://www.w3.org/2000/svg", "text");
      kv.setAttribute("x", n.x + 48); kv.setAttribute("y", ay);
      kv.setAttribute("fill", "#cbd5e1"); kv.setAttribute("font-size", "9.6");
      const line = `${a.k}: ${a.v}`;
      kv.textContent = line.length > 34 ? line.slice(0, 33) + "…" : line;
      g.appendChild(kv);
    });

    dNodesLayer.appendChild(g);
    dNodeEls.set(n.id, g);
  });

  if (!dSelectedId && data.nodes.length) dSelectedId = data.nodes[0].id;
  if (resetView) fitDiagramToStage();
  updateDiagramHighlights();
  renderDiagramInspector();
}

function fitDiagramToStage() {
  const cw = dWrap.clientWidth || 1000;
  const ch = dWrap.clientHeight || 680;
  const pad = 28;
  dScale = Math.min((cw - pad * 2) / dMaxX, (ch - pad * 2) / dMaxY, 1.0);
  dPanX = (cw - dMaxX * dScale) / 2;
  dPanY = Math.max(16, (ch - dMaxY * dScale) / 2);
  applyDiagramTransform();
}

function applyDiagramTransform() {
  dViewport.setAttribute("transform", `translate(${dPanX}, ${dPanY}) scale(${dScale})`);
  document.getElementById("dZoomPct").textContent = `${Math.round(dScale * 100)}%`;
}

function clientToDiagramPt(clientX, clientY) {
  const rect = dSvg.getBoundingClientRect();
  return { x: clientX - rect.left, y: clientY - rect.top };
}

function zoomDiagramAt(factor, clientX, clientY) {
  const nextScale = Math.min(3.5, Math.max(0.2, dScale * factor));
  if (nextScale === dScale) return;
  const p = clientToDiagramPt(clientX, clientY);
  const ratio = nextScale / dScale;
  dPanX = p.x - (p.x - dPanX) * ratio;
  dPanY = p.y - (p.y - dPanY) * ratio;
  dScale = nextScale;
  applyDiagramTransform();
}

dWrap.onmousedown = (e) => {
  if (e.target.closest(".d-node")) return;
  dPanning = true;
  const p = clientToDiagramPt(e.clientX, e.clientY);
  dStartX = p.x - dPanX; dStartY = p.y - dPanY;
};
dWrap.onmouseleave = () => { if (dHoveredId !== null) { dHoveredId = null; updateDiagramHighlights(); } };
window.addEventListener("mousemove", (e) => {
  if (!dPanning) return;
  const p = clientToDiagramPt(e.clientX, e.clientY);
  dPanX = p.x - dStartX; dPanY = p.y - dStartY;
  applyDiagramTransform();
});
window.addEventListener("mouseup", () => { dPanning = false; });
dWrap.addEventListener("wheel", (e) => {
  e.preventDefault();
  zoomDiagramAt(e.deltaY < 0 ? 1.12 : 0.89, e.clientX, e.clientY);
}, { passive: false });

document.getElementById("dZoomIn").onclick = () => { const r = dWrap.getBoundingClientRect(); zoomDiagramAt(1.2, r.left + r.width / 2, r.top + r.height / 2); };
document.getElementById("dZoomOut").onclick = () => { const r = dWrap.getBoundingClientRect(); zoomDiagramAt(0.83, r.left + r.width / 2, r.top + r.height / 2); };
document.getElementById("dZoomReset").onclick = () => fitDiagramToStage();

function switchWorkspace(wsId) {
  activeWorkspace = wsId;
  const isGraph = wsId === "wsGraph";
  document.getElementById("wsGraph").classList.toggle("active", isGraph);
  document.getElementById("wsDiagram").classList.toggle("active", !isGraph);
  document.querySelectorAll("[data-ws]").forEach(b => b.classList.toggle("active", b.dataset.ws === wsId));
  document.getElementById("navGraphTab").classList.toggle("active", wsId === "wsGraph");
  document.getElementById("navOfficialTab").classList.toggle("active", wsId === "wsOfficial");
  document.getElementById("navInstancesTab").classList.toggle("active", wsId === "wsInstances");
  document.getElementById("graphTopControls").style.display = isGraph ? "flex" : "none";
  document.getElementById("rightInspector").style.display = isGraph ? "" : "none";
  if (isGraph) {
    Graph.resumeAnimation();
    setTimeout(handleResize, 60);
  } else {
    Graph.pauseAnimation();
    dSelectedId = null;
    dHoveredId = null;
    renderProjectButtons();
    renderUnifiedDiagram(true);
  }
}

document.querySelectorAll("[data-ws]").forEach(btn => btn.onclick = () => switchWorkspace(btn.dataset.ws));
document.getElementById("navGraphTab").onclick = () => switchWorkspace("wsGraph");
document.getElementById("navOfficialTab").onclick = () => switchWorkspace("wsOfficial");
document.getElementById("navInstancesTab").onclick = () => switchWorkspace("wsInstances");

// Init
initCypherDock();
rebuildGraph();
applyLanguage(currentLang);
handleResize();
setTimeout(() => Graph.zoomToFit(600, 35), 450);
</script>
</body>
</html>
"""


def main() -> None:
    db = kuzu.Database(str(DB_DIR))
    conn = kuzu.Connection(db)
    out = export_graph_html(conn, ROOT_DIR / "src" / "toicar_graph.html")
    print(f"Visualizador unificado gerado em: {out}")


if __name__ == "__main__":
    main()
