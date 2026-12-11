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
    "HAS_RESEARCH_PRODUCT",
    "FUNDED_BY",
    "FUNDS",
    "AWARDS",
    "AWARD",
    "SUPPORTS",
    "PARTICIPATES_IN_PROJECT",
    "HAS_PARTICIPANT",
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
        "title": "1. Trajetória Temporal de Afiliações (Joelle Al Hage)",
        "title_fr": "1. Trajectoire Temporelle d'Affiliations (Joelle Al Hage)",
        "title_en": "1. Temporal Affiliation Trajectory (Joelle Al Hage)",
        "title_ar": "1. المسار الزمني للانتماءات (Joelle Al Hage)",
        "desc": "Por quê: Valida o modelo temporal — em quais datas Joelle Al Hage publicou, em qual projeto, com qual papel (leader/member) e afiliada a qual instituição.",
        "desc_fr": "Pourquoi : Valide le modèle temporel — dates de publication, projet, rôle (leader/member) et institution exacte.",
        "desc_en": "Why: Validates the temporal model — publication dates, project, role (leader/member), and exact institution.",
        "desc_ar": "السبب: التحقق من النموذج الزمني — تواريخ النشر، المشروع، الدور (قائد/عضو)، والمؤسسة الدقيقة للانتماء.",
        "query": (
            "MATCH (a:Author)-[:HOLDS_AFFILIATION]->(aff:Affiliation)-[:RECORDED_FOR]->(pub)<-[:HAS_RESEARCH_PRODUCT]-(p:Project)\n"
            "WHERE a.full_name CONTAINS 'Al Hage'\n"
            "MATCH (aff)-[:AFFILIATED_AT]->(org)\n"
            "RETURN a, pub, p, org, aff.affiliation_date AS data_pub, p.acronym AS projeto, "
            "aff.role AS papel, collect(DISTINCT org.name + ' [' + label(org) + ']') AS afiliacoes, pub.title AS publicacao\n"
            "ORDER BY data_pub DESC"
        ),
    },
    {
        "title": "2. Produção por Pesquisador × Ano × Instituição",
        "title_fr": "2. Production par Chercheur × Année × Institution",
        "title_en": "2. Output by Researcher × Year × Institution",
        "title_ar": "2. الإنتاج العلمي حسب الباحث × السنة × المؤسسة",
        "desc": "Por quê: Mostra quantas publicações cada pesquisador produziu em cada ano estando afiliado a cada organização real (Universidade, Laboratório ou Empresa).",
        "desc_fr": "Pourquoi : Mesure le volume annuel par chercheur et par institution d'affiliation réelle.",
        "desc_en": "Why: Measures annual publication count per researcher and their true affiliated institution.",
        "desc_ar": "السبب: قياس عدد المنشورات السنوي لكل باحث مع مؤسسته الحقيقية (جامعة، مختبر أو شركة).",
        "query": (
            "MATCH (a:Author)-[:HOLDS_AFFILIATION]->(aff:Affiliation)-[:RECORDED_FOR]->(pub)\n"
            "MATCH (aff)-[:AFFILIATED_AT]->(org)\n"
            "WHERE pub.publication_year > 0\n"
            "RETURN a, org, a.full_name AS pesquisador, pub.publication_year AS ano, "
            "org.name AS organizacao, label(org) AS tipo_org, count(DISTINCT pub) AS qtd_pubs\n"
            "ORDER BY qtd_pubs DESC, ano DESC\n"
            "LIMIT 15"
        ),
    },
    {
        "title": "3. Pontes entre Projetos e Mudança de Papel (leader/member)",
        "title_fr": "3. Ponts entre Projets et Changement de Rôle (leader/member)",
        "title_en": "3. Cross-Project Bridges & Role Changes (leader/member)",
        "title_ar": "3. الجسور بين المشاريع وتغيّر الدور (قائد/عضو)",
        "desc": "Por quê: Identifica pesquisadores que conectam múltiplos projetos (ToICar, PRETIV, TAURUS) e se atuam como coordenador (leader) ou membro (member).",
        "desc_fr": "Pourquoi : Identifie les chercheurs présents dans plusieurs projets et l'évolution de leur rôle.",
        "desc_en": "Why: Identifies researchers bridging multiple projects and how their role changes across projects.",
        "desc_ar": "السبب: تحديد الباحثين الذين يربطون بين عدة مشاريع وكيف يتغير دورهم بين قائد (leader) وعضو (member).",
        "query": (
            "MATCH (a:Author)-[:HOLDS_AFFILIATION]->(aff:Affiliation)-[:RECORDED_FOR]->(pub)<-[:HAS_RESEARCH_PRODUCT]-(p:Project)\n"
            "WITH a, p, collect(DISTINCT aff.role) AS roles, count(DISTINCT pub) AS pubs\n"
            "WITH a, collect(p.acronym + ' (' + roles[1] + ', ' + CAST(pubs AS STRING) + ' pubs)') AS projetos, count(DISTINCT p) AS n_proj\n"
            "WHERE n_proj > 1\n"
            "RETURN a, a.full_name AS pesquisador, n_proj AS total_projetos, projetos\n"
            "ORDER BY n_proj DESC, pesquisador ASC\n"
            "LIMIT 15"
        ),
    },
    {
        "title": "4. Recomendação de Colaboradores UTC (Robótica / Automática)",
        "title_fr": "4. Recommandation de Collaborateurs UTC (Robotique / Automatique)",
        "title_en": "4. UTC Collaborator Recommendation (Robotics / Control)",
        "title_ar": "4. توصية متعاونين من UTC (الروبوتات / التحكم الآلي)",
        "desc": "Por quê: Objetivo central do sistema — recomenda pesquisadores realmente afiliados à UTC que publicam em Robótica/Automática (HAL) e ainda não participaram do ToICar.",
        "desc_fr": "Pourquoi : Objectif central — recommande des chercheurs affiliés à l'UTC en Robotique/Automatique hors ToICar.",
        "desc_en": "Why: Core recommendation goal — finds true UTC researchers in Robotics/Control who have not yet collaborated in ToICar.",
        "desc_ar": "السبب: الهدف الأساسي للنظام — اقتراح باحثين منتسبين فعلياً لجامعة UTC في مجال الروبوتات/التحكم ولم يشاركوا بعد في ToICar.",
        "query": (
            "MATCH (cand:Author)-[:AUTHORED]->(pub)-[:COVERS_DOMAIN]->(d:Domain)\n"
            "WHERE d.id IN ['domain:hal:info.info-rb', 'domain:hal:spi.auto']\n"
            "MATCH (cand)-[:HOLDS_AFFILIATION]->(aff:Affiliation)-[:RECORDED_FOR]->(pub)\n"
            "MATCH (aff)-[:AFFILIATED_AT]->(u:University {ror: 'https://ror.org/04y5kwa70'})\n"
            "MATCH (p:Project)-[:HAS_RESEARCH_PRODUCT]->(pub)\n"
            "WHERE NOT EXISTS {\n"
            "  MATCH (:Project {reference: 'ANR-21-CE33-0012'})-[:HAS_RESEARCH_PRODUCT]->(tp)<-[:AUTHORED]-(cand)\n"
            "}\n"
            "RETURN cand, u, cand.full_name AS candidato, u.acronym AS universidade, "
            "collect(DISTINCT p.acronym) AS projetos, count(DISTINCT pub) AS pubs_no_dominio\n"
            "ORDER BY pubs_no_dominio DESC\n"
            "LIMIT 12"
        ),
    },
    {
        "title": "5. Auditoria de Cobertura de Afiliações Reais por Projeto",
        "title_fr": "5. Audit de Couverture des Affiliations Réelles par Projet",
        "title_en": "5. True Affiliation Coverage Audit per Project",
        "title_ar": "5. تدقيق تغطية الانتماءات الحقيقية لكل مشروع",
        "desc": "Por quê: Mede a qualidade dos dados — quantos autores/publicações possuem afiliação autor-específica resolvida no ROR vs. sem afiliação (deixados vazios sem chute).",
        "desc_fr": "Pourquoi : Mesure la qualité — combien d'auteurs ont une affiliation ROR vérifiée par auteur vs vide.",
        "desc_en": "Why: Audits data fidelity — how many publications/authors have verified per-author ROR affiliations vs left empty.",
        "desc_ar": "السبب: قياس جودة البيانات — عدد المنشورات/المؤلفين ذوي الانتماءات المؤكدة عبر ROR مقابل الخالية دون تخمين.",
        "query": (
            "MATCH (p:Project)-[:HAS_RESEARCH_PRODUCT]->(pub)\n"
            "OPTIONAL MATCH (aff:Affiliation)-[:RECORDED_FOR]->(pub)\n"
            "RETURN p, p.acronym AS projeto, count(DISTINCT pub) AS total_pubs, "
            "count(DISTINCT CASE WHEN aff IS NOT NULL THEN pub.id END) AS pubs_com_afiliacao_ror, "
            "count(DISTINCT aff.id) AS total_nos_affiliation\n"
            "ORDER BY total_pubs DESC"
        ),
    },
    {
        "title": "6. Rastreabilidade Completa: Financiamento → Coordenador → Produção",
        "title_fr": "6. Traçabilité Complète : Financement → Coordinateur → Production",
        "title_en": "6. Full Traceability: Funding → Coordinator → Output",
        "title_ar": "6. التتبع الكامل: التمويل ← المنسّق ← الإنتاج العلمي",
        "desc": "Por quê: Conecta a agência financiadora (ANR) ao Call for Project (valor e chamada OpenAlex), ao Projeto (OpenAIRE), ao líder (leader) e ao volume de publicações e autores.",
        "desc_fr": "Pourquoi : Relie l'ANR au Call for Project (montant), au Projet, au leader et aux publications générées.",
        "desc_en": "Why: Traces ANR funding to Call for Project (budget & scheme), Project, lead investigator, and resulting publications.",
        "desc_ar": "السبب: ربط جهة التمويل (ANR) بدعوة المشروع (الميزانية والبرنامج)، والمشروع، والمنسّق الرئيسي، وحجم المنشورات والمؤلفين.",
        "query": (
            "MATCH (f:FundingAgency)-[:AWARDS]->(c:CallForProject)-[:SUPPORTS]->(p:Project)\n"
            "OPTIONAL MATCH (leader:Author)-[:IS_RESPONSIBLE_FOR]->(p)\n"
            "OPTIONAL MATCH (p)-[:HAS_RESEARCH_PRODUCT]->(pub)\n"
            "OPTIONAL MATCH (aut:Author)-[:PARTICIPATED_AT]->(p)\n"
            "RETURN f, c, p, p.acronym AS projeto, c.reference AS anr_code, c.amount AS valor_eur, "
            "c.scheme AS chamada, collect(DISTINCT leader.full_name) AS coordenador, "
            "count(DISTINCT pub) AS pubs, count(DISTINCT aut) AS autores\n"
            "ORDER BY valor_eur ASC"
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


def export_graph_html(conn: kuzu.Connection, output_path: Path, max_embedded_nodes: int = 1500) -> Path:
    """Export the unified EdgeWatch 3D WebGL visualizer + Official Schema + Real Instances.

    Scale protection: when KuzuDB exceeds `max_embedded_nodes` (mass UTC ingestion), embeds a fast
    priority seed subgraph (Projects, CallForProjects, Organizations, top recent publications/authors)
    so the browser stays instant while `/api/cypher` queries the entire KuzuDB database live.
    """
    graph_data = extract_full_graph(conn)
    total_nodes_db = len(graph_data["nodes"])
    total_edges_db = len(graph_data["edges"])
    if len(graph_data["nodes"]) > max_embedded_nodes:
        priority = {"Project", "CallForProject", "University", "Laboratory", "FundingAgency", "Company", "Domain"}
        keep_ids: set[str] = {n["id"] for n in graph_data["nodes"] if n["table"] in priority}
        for n in graph_data["nodes"]:
            if len(keep_ids) >= max_embedded_nodes:
                break
            if n["table"] != "Affiliation":
                keep_ids.add(n["id"])
        graph_data = {
            "nodes": [n for n in graph_data["nodes"] if n["id"] in keep_ids],
            "edges": [e for e in graph_data["edges"] if e["source"] in keep_ids and e["target"] in keep_ids],
        }
    diagrams_data = build_all_projects_instances(conn)
    payload_json = json.dumps(graph_data, ensure_ascii=False)
    presets_json = json.dumps(PRESET_CYPHER_QUERIES, ensure_ascii=False)
    diagrams_json = json.dumps(diagrams_data, ensure_ascii=False)
    stats_json = json.dumps({"nodes": total_nodes_db, "edges": total_edges_db})
    html = (
        _HTML_TEMPLATE
        .replace("__GRAPH_DATA_JSON__", payload_json)
        .replace("__PRESETS_JSON__", presets_json)
        .replace("__DIAGRAMS_JSON__", diagrams_json)
        .replace("__GRAPH_STATS_JSON__", stats_json)
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>EdgeWatch</title>
  <script src="https://unpkg.com/three@0.160.0/build/three.min.js"></script>
  <script src="https://unpkg.com/three-spritetext@1.9.1/dist/three-spritetext.min.js"></script>
  <script src="https://unpkg.com/3d-force-graph@1.73.4/dist/3d-force-graph.min.js"></script>
  <style>
    :root {
      /* EdgeWatch dark design tokens — pastel red accent */
      --bg-canvas: #08090a;
      --bg-panel: #0f1012;
      --bg-elevated: #16171a;
      --bg-hover: #1d1e22;
      --border: rgba(255, 255, 255, 0.08);
      --border-strong: rgba(255, 255, 255, 0.14);
      --text-primary: #f7f8f8;
      --text-secondary: #8a8f98;
      --text-muted: #5c6068;
      --accent: #e07a7a;
      --accent-hover: #ea8c8c;
      --accent-soft: rgba(224, 122, 122, 0.16);
      --accent-tint: #f5b8b8;
      --danger: #e5484d;
      --ok: #30a46c;
      --font-sans: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }

    body.light-mode {
      /* EdgeWatch light design tokens — pastel red accent */
      --bg-canvas: #f4f5f7;
      --bg-panel: #ffffff;
      --bg-elevated: #f1f3f6;
      --bg-hover: #e7eaef;
      --border: rgba(15, 23, 42, 0.1);
      --border-strong: rgba(15, 23, 42, 0.18);
      --text-primary: #111827;
      --text-secondary: #4b5563;
      --text-muted: #6b7280;
      --accent: #d66565;
      --accent-hover: #c55353;
      --accent-soft: rgba(214, 101, 101, 0.14);
      --accent-tint: #b93c3c;
      --danger: #dc2626;
      --ok: #15803d;
    }
    body.light-mode ::-webkit-scrollbar-thumb { background: rgba(15, 23, 42, 0.16); }
    body.light-mode ::-webkit-scrollbar-thumb:hover { background: rgba(15, 23, 42, 0.28); }
    body.light-mode kbd { background: rgba(15, 23, 42, 0.05); }
    body.light-mode .btn:hover { border-color: rgba(15, 23, 42, 0.28); }
    body.light-mode .ws-page-btn:hover { background: rgba(15, 23, 42, 0.05); }
    body.light-mode .ws-page-btn.active { color: #ffffff; border-color: transparent; }
    body.light-mode .ws-page-btn.active .count-tag { background: rgba(255, 255, 255, 0.22); color: #ffffff; }
    body.light-mode .cypher-q-banner { background: rgba(214, 101, 101, 0.1); color: #7f1d1d; }
    body.light-mode .canvas-hint { background: rgba(255, 255, 255, 0.9); color: var(--text-secondary); }
    body.light-mode .dock-header { background: #f8f9fb; }
    body.light-mode .dock-presets { background: #f1f3f6; }
    body.light-mode .cypher-textarea { color: #111827; }
    body.light-mode .res-table th { background: #eef0f4; }
    body.light-mode .svg-stage {
      background: radial-gradient(circle at 1px 1px, rgba(15, 23, 42, 0.09) 1px, transparent 0) 0 0 / 24px 24px, var(--bg-canvas);
    }
    body.light-mode .d-node.cypher-hit .box-rect { stroke: #111827 !important; }
    body.light-mode .s-node.selected .s-rect { stroke: #111827 !important; }
    body.light-mode .ws-logo { color: #ffffff !important; }
    .theme-toggle-btn {
      width: 30px;
      height: 28px;
      padding: 0;
      justify-content: center;
      font-size: 14px;
      line-height: 1;
    }
    body.rtl-text .ws-nav-card,
    body.rtl-text .rail-section,
    body.rtl-text .rail-nav-group,
    body.rtl-text .insp-top,
    body.rtl-text .insp-hero,
    body.rtl-text .insp-scroll,
    body.rtl-text .dock-presets,
    body.rtl-text .preset-item,
    body.rtl-text .cypher-q-banner,
    body.rtl-text .empty-state,
    body.rtl-text .canvas-hint {
      direction: rtl;
      text-align: right;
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
      border-color: rgba(224, 122, 122, 0.45);
      color: var(--accent-tint);
    }
    .btn.danger {
      background: rgba(229, 72, 77, 0.12);
      border-color: rgba(229, 72, 77, 0.35);
      color: #ff8a8e;
    }

    /* ==================== LEFT SIDEBAR (Linear Navigation & Filters) ==================== */
    aside.left-rail {
      width: 244px;
      min-width: 244px;
      background: var(--bg-panel);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      transition: width 0.16s ease, min-width 0.16s ease;
    }
    aside.left-rail.collapsed {
      width: 0 !important;
      min-width: 0 !important;
      border-right: none !important;
      overflow: hidden !important;
      padding: 0 !important;
    }
    .ws-nav-card {
      margin: 6px 8px 10px;
      padding: 6px;
      background: rgba(224, 122, 122, 0.07);
      border: 1px solid rgba(224, 122, 122, 0.28);
      border-radius: 9px;
      display: flex;
      flex-direction: column;
      gap: 3px;
    }
    .ws-nav-title {
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--accent-tint);
      padding: 2px 6px 4px;
    }
    .ws-page-btn {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 7px 8px;
      border-radius: 6px;
      cursor: pointer;
      color: var(--text-secondary);
      font-size: 12.5px;
      font-weight: 500;
      border: 1px solid transparent;
      transition: background 0.12s, color 0.12s, border-color 0.12s;
    }
    .ws-page-btn:hover {
      background: rgba(255, 255, 255, 0.05);
      color: var(--text-primary);
    }
    .ws-page-btn.active {
      background: var(--accent);
      color: #16090a;
      font-weight: 600;
      border-color: rgba(255, 255, 255, 0.22);
    }
    .ws-page-btn.active .count-tag {
      background: rgba(0, 0, 0, 0.2);
      color: #16090a;
    }
    .cypher-q-banner {
      background: rgba(224, 122, 122, 0.1);
      border: 1px solid rgba(224, 122, 122, 0.3);
      border-radius: 6px;
      padding: 5px 8px;
      font-size: 11px;
      color: #f7d2d2;
      line-height: 1.35;
      margin-bottom: 5px;
    }
    .bar-collapse-btn {
      background: transparent;
      border: 1px solid var(--border);
      color: var(--text-secondary);
      border-radius: 5px;
      padding: 2px 6px;
      font-size: 12px;
      line-height: 1.2;
      cursor: pointer;
    }
    .bar-collapse-btn:hover { background: var(--bg-hover); color: var(--text-primary); border-color: var(--border-strong); }
    .edge-handle {
      position: fixed;
      z-index: 40;
      background: var(--bg-panel);
      border: 1px solid var(--border-strong);
      color: var(--text-secondary);
      cursor: pointer;
      display: none;
      align-items: center;
      justify-content: center;
      font-size: 12px;
      font-weight: 700;
      transition: left 0.16s ease, right 0.16s ease, background 0.12s, color 0.12s, border-color 0.12s;
    }
    .edge-handle:hover { background: var(--bg-hover); color: var(--accent-tint); border-color: var(--accent); }
    .edge-handle.visible { display: flex; }
    .edge-handle-left { display: flex; left: 244px; top: 50%; transform: translateY(-50%); width: 22px; height: 54px; border-left: none; border-radius: 0 8px 8px 0; }
    .edge-handle-left.is-collapsed { left: 0; }
    .edge-handle-right { display: flex; right: 315px; top: 50%; transform: translateY(-50%); width: 22px; height: 54px; border-right: none; border-radius: 8px 0 0 8px; }
    .edge-handle-right.is-collapsed { right: 0; }
    .edge-handle-bottom { left: 50%; bottom: 0; transform: translateX(-50%); padding: 4px 14px; border-bottom: none; border-radius: 8px 8px 0 0; gap: 6px; }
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
    .rel-code { font-family: var(--font-mono); font-size: 10.5px; color: var(--accent-tint); }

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
    .badge-ORCID { background: #65a30d; }
    .badge-OAIRE { background: #2563eb; }
    .badge-OALEX { background: #7c3aed; }
    .badge-ROR   { background: #d97706; }
    .badge-SCANR { background: #16a34a; }
    .d-node { cursor: pointer; transition: opacity 0.14s; }
    .d-node.dimmed { opacity: 0.14; }
    .d-node.selected .box-rect { stroke-width: 2.5px !important; }
    .d-node.cypher-hit .box-rect { stroke: #f7f8f8 !important; stroke-width: 2.8px !important; }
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
      color: #f5b8b8;
      line-height: 1.5;
    }
  </style>
</head>
<body>

<!-- LEFT NAVIGATION & FILTERS RAIL -->
<aside class="left-rail" id="leftRail">
  <div class="ws-header">
    <div class="ws-brand">
      <div class="ws-logo" style="color:#16090a;">E</div>
      <span>EdgeWatch</span>
    </div>
  </div>

  <div class="ws-nav-card">
    <div class="ws-nav-title" data-i18n="workspace">Navegar Páginas</div>
    <div class="ws-page-btn active" id="navGraphTab">
      <span class="nav-left"><span>◈</span><span class="txt" data-i18n="tab_graph_full">Grafo 3D</span></span>
      <span class="count-tag">3D</span>
    </div>
    <div class="ws-page-btn" id="navOfficialTab">
      <span class="nav-left"><span>⊞</span><span class="txt" data-i18n="tab_official">Esquema</span></span>
      <span class="count-tag">HAL</span>
    </div>
    <div class="ws-page-btn" id="navInstancesTab">
      <span class="nav-left"><span>◎</span><span class="txt" data-i18n="tab_instances">Instâncias Reais</span></span>
      <span class="count-tag" id="projCountBadge">3</span>
    </div>
  </div>

  <div class="rail-search">
    <input type="text" id="searchInput" class="input" placeholder="Buscar nó + Enter..." />
  </div>

  <div class="rail-section"><span data-i18n="graph_totals">Totais do Grafo</span></div>
  <div class="rail-nav-group">
    <div class="nav-item" style="cursor:default;"><span class="nav-left"><span class="txt" data-i18n="total_nodes_lbl">Nós</span></span><span class="count-tag" id="totalGraphNodes">0</span></div>
    <div class="nav-item" style="cursor:default;"><span class="nav-left"><span class="txt" data-i18n="total_edges_lbl">Relações</span></span><span class="count-tag" id="totalGraphEdges">0</span></div>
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
    <div class="spacer"></div>
    <div id="graphTopControls" style="display:flex;align-items:center;gap:6px;">
      <button class="btn ghost" id="toggleLabelsBtn">Rótulos 3D: ON</button>
      <button class="btn ghost" id="resetCamBtn" data-i18n="center">Centralizar</button>
    </div>
    <div class="seg-tabs" id="langSwitcher" title="Idioma / Langue / Language / اللغة" style="margin-left:6px;">
      <button class="seg-tab active" data-lang="pt">PT</button>
      <button class="seg-tab" data-lang="fr">FR</button>
      <button class="seg-tab" data-lang="en">EN</button>
      <button class="seg-tab" data-lang="ar">AR</button>
    </div>
    <button class="btn ghost theme-toggle-btn" id="themeToggleBtn" title="Alternar tema claro / escuro" aria-label="Alternar tema claro / escuro">☀</button>
  </div>

  <!-- WORKSPACE 1: 3D GRAPH -->
  <div id="wsGraph" class="workspace-pane active" style="flex-direction:column;">
    <div class="stage">
      <div id="graph3d"></div>
      <div class="canvas-hint" data-i18n="canvas_hint">Arraste: girar 3D • Scroll: zoom • Clique no nó: inspecionar • Clique no fundo: limpar seleção</div>
    </div>
  </div>

  <!-- WORKSPACE 2 & 3: UNIFIED OFFICIAL SCHEMA & REAL INSTANCES (HAL-FIRST + PROVENANCE) -->
  <div id="wsDiagram" class="workspace-pane">
    <div class="schema-shell">
      <div class="schema-subbar">
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-HAL">HAL</span> <span data-i18n="chip_hal">Base + Domínios</span></span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-ORCID">ORCID</span> <span data-i18n="chip_orcid">Pessoa / ID</span></span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-OALEX">OALEX</span> <span data-i18n="chip_oalex">Call for Project + PI</span></span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-OAIRE">OAIRE</span> <span data-i18n="chip_oaire">Projeto</span></span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-ROR">ROR</span> <span data-i18n="chip_ror">Organizações</span></span>
        <span class="src-chip" style="cursor:default;"><span class="badge-src badge-SCANR">SCANR</span> <span data-i18n="chip_scanr">Patentes/SIREN</span></span>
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
        <aside class="right-inspector" id="diagramInspector"></aside>
      </div>
    </div>
  </div>

  <!-- SHARED BOTTOM CYPHER DOCK (AVAILABLE IN BOTH 3D GRAPH & INSTÂNCIAS REAIS) -->
  <section class="cypher-dock" id="cypherDock">
    <div class="dock-header">
      <div class="dock-title" data-i18n="cypher_dock_title">Console Cypher</div>
      <span class="dock-status" id="cypherStatus">Pronto — selecione uma consulta ou escreva Cypher</span>
      <div class="spacer"></div>
      <button class="bar-collapse-btn" id="closeDockBtn" title="Recolher Console Cypher">▾</button>
    </div>
    <div class="dock-body">
      <div class="dock-presets" id="presetGrid"></div>
      <div class="dock-editor">
        <div class="cypher-q-banner" id="cypherQuestionBanner"></div>
        <textarea id="cypherInput" class="cypher-textarea" spellcheck="false" placeholder="MATCH (n) RETURN n LIMIT 10"></textarea>
        <div class="editor-bar">
          <button class="btn primary" id="runCypherBtn"><span data-i18n="run">Executar</span> <kbd style="color:#fff;border-color:rgba(255,255,255,0.25);">⌃↵</kbd></button>
          <label class="check-inline">
            <input type="checkbox" id="filterGraphByCypher" checked />
            <span data-i18n="filter_3d">Filtrar / destacar grafo</span>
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

<!-- RIGHT SIDEBAR: DEDICATED NODE INSPECTOR ONLY -->
<aside class="right-inspector" id="rightInspector">
  <div class="insp-top">
    <span data-i18n="node_properties">Propriedades do Nó</span>
    <span class="count-tag" id="inspSourceTag"></span>
  </div>
  <div id="inspectorContent" style="display:flex;flex-direction:column;flex:1;overflow:hidden;"></div>
</aside>

<!-- SIDE & BOTTOM EDGE TOGGLE HANDLES (COLLAPSE + EXPAND ON THE BARS THEMSELVES) -->
<button class="edge-handle edge-handle-left" id="expandLeftBtn" title="Recolher / expandir barra lateral">‹</button>
<button class="edge-handle edge-handle-right" id="expandRightBtn" title="Recolher / expandir inspetor">›</button>
<button class="edge-handle edge-handle-bottom" id="expandCypherBtn" title="Expandir Console Cypher">▴ <span data-i18n="cypher_console">Console Cypher</span></button>

<script>
const RAW_GRAPH = __GRAPH_DATA_JSON__;
const PRESET_QUERIES = __PRESETS_JSON__;
const DIAGRAMS_DATA = __DIAGRAMS_JSON__;
const GRAPH_STATS = __GRAPH_STATS_JSON__;

// Minimalist matte Linear palette — 1-to-1 with every exact class in Graph.png
const COLORS = {
  Project:         { color: "#e07a7a", size: 9.0 },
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

// ==================== I18N (PT-BR / FR / EN / AR) ====================
const I18N = {
  pt: {
    workspace: "Navegar Páginas",
    tab_graph_full: "Grafo 3D",
    tab_official: "Esquema",
    tab_instances: "Instâncias Reais",
    tab_graph: "Grafo 3D",
    graph_totals: "Totais do Grafo",
    total_nodes_lbl: "Nós",
    total_edges_lbl: "Relações",
    classes_filter: "Classes (ocultar / mostrar)",
    individual_nodes: "Nós Individuais",
    restore: "Restaurar",
    search_node: "Buscar nó + Enter...",
    filter_node: "Filtrar nó individual...",
    labels_3d: "Rótulos 3D",
    center: "Centralizar",
    cypher_console: "Console Cypher",
    inspector: "Inspetor",
    canvas_hint: "Arraste: girar 3D • Scroll: zoom • Clique no nó: inspecionar • Clique no fundo: limpar seleção",
    cypher_dock_title: "Console Cypher",
    cypher_ready: "Pronto — selecione uma consulta ou escreva Cypher",
    cypher_running: "Executando no KuzuDB...",
    cypher_offline: "Servidor offline — rode: uv run python -m src.api.server",
    hide: "Ocultar",
    run: "Executar",
    filter_3d: "Filtrar / destacar grafo",
    clear_filter: "Limpar filtro",
    cypher_empty: "Clique em uma consulta pronta à esquerda ou pressione <strong>Ctrl + Enter</strong> para consultar o KuzuDB em tempo real.",
    no_results: "Nenhum resultado retornado.",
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
    classes_word: "classes",
    relations_word: "relações",
    instances_word: "instâncias",
    persons_word: "pessoas",
    domains_hal_word: "domínios HAL",
    orgs_ror_word: "orgs ROR",
    class_fallback: "Classe",
    schema_tag: "ESQUEMA",
    real_tag: "REAL",
    attrs_provenance: "Atributos & Proveniência",
    relations: "Relações",
    cypher_query_lbl: "Consulta Cypher",
    clear_to_return: "clique \"Limpar filtro\" para voltar",
    showing_prefix: "Mostrando 80 de",
    use_search_above: "use a busca acima",
    switch_to_light: "Mudar para modo claro",
    switch_to_dark: "Mudar para modo escuro",
    chip_hal: "Base + Domínios",
    chip_orcid: "Pessoa / ID",
    chip_oalex: "Call for Project + PI",
    chip_oaire: "Projeto",
    chip_ror: "Organizações",
    chip_scanr: "Patentes/SIREN"
  },
  fr: {
    workspace: "Navigation",
    tab_graph_full: "Graphe 3D",
    tab_official: "Schéma",
    tab_instances: "Instances Réelles",
    tab_graph: "Graphe 3D",
    graph_totals: "Totaux du Graphe",
    total_nodes_lbl: "Nœuds",
    total_edges_lbl: "Relations",
    classes_filter: "Classes (masquer / afficher)",
    individual_nodes: "Nœuds individuels",
    restore: "Restaurer",
    search_node: "Rechercher un nœud + Entrée...",
    filter_node: "Filtrer un nœud...",
    labels_3d: "Étiquettes 3D",
    center: "Centrer",
    cypher_console: "Console Cypher",
    inspector: "Inspecteur",
    canvas_hint: "Glisser : pivoter 3D • Molette : zoom • Cliquer sur un nœud : inspecter • Cliquer dans le vide : désélectionner",
    cypher_dock_title: "Console Cypher",
    cypher_ready: "Prêt — sélectionnez une requête ou écrivez du Cypher",
    cypher_running: "Exécution dans KuzuDB...",
    cypher_offline: "Serveur hors ligne — lancez : uv run python -m src.api.server",
    hide: "Masquer",
    run: "Exécuter",
    filter_3d: "Filtrer / surligner le graphe",
    clear_filter: "Effacer le filtre",
    cypher_empty: "Cliquez sur une requête prête à gauche ou appuyez sur <strong>Ctrl + Entrée</strong> pour interroger KuzuDB en temps réel.",
    no_results: "Aucun résultat retourné.",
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
    classes_word: "classes",
    relations_word: "relations",
    instances_word: "instances",
    persons_word: "personnes",
    domains_hal_word: "domaines HAL",
    orgs_ror_word: "orgs ROR",
    class_fallback: "Classe",
    schema_tag: "SCHÉMA",
    real_tag: "RÉEL",
    attrs_provenance: "Attributs & Provenance",
    relations: "Relations",
    cypher_query_lbl: "Requête Cypher",
    clear_to_return: "cliquez sur « Effacer le filtre » pour revenir",
    showing_prefix: "Affichage de 80 sur",
    use_search_above: "utilisez la recherche ci-dessus",
    switch_to_light: "Passer en mode clair",
    switch_to_dark: "Passer en mode sombre",
    chip_hal: "Base + Domaines",
    chip_orcid: "Personne / ID",
    chip_oalex: "Call for Project + PI",
    chip_oaire: "Projet",
    chip_ror: "Organisations",
    chip_scanr: "Brevets/SIREN"
  },
  en: {
    workspace: "Navigate Pages",
    tab_graph_full: "3D Graph",
    tab_official: "Schema",
    tab_instances: "Real Instances",
    tab_graph: "3D Graph",
    graph_totals: "Graph Totals",
    total_nodes_lbl: "Nodes",
    total_edges_lbl: "Relations",
    classes_filter: "Classes (hide / show)",
    individual_nodes: "Individual Nodes",
    restore: "Restore",
    search_node: "Search node + Enter...",
    filter_node: "Filter individual node...",
    labels_3d: "3D Labels",
    center: "Center",
    cypher_console: "Cypher Console",
    inspector: "Inspector",
    canvas_hint: "Drag: orbit 3D • Scroll: zoom • Click node: inspect • Click background: clear selection",
    cypher_dock_title: "Cypher Console",
    cypher_ready: "Ready — pick a preset query or write Cypher",
    cypher_running: "Running on KuzuDB...",
    cypher_offline: "Server offline — run: uv run python -m src.api.server",
    hide: "Hide",
    run: "Run",
    filter_3d: "Filter / highlight graph",
    clear_filter: "Clear filter",
    cypher_empty: "Click a preset query on the left or press <strong>Ctrl + Enter</strong> to query KuzuDB live.",
    no_results: "No rows returned.",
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
    classes_word: "classes",
    relations_word: "relations",
    instances_word: "instances",
    persons_word: "persons",
    domains_hal_word: "HAL domains",
    orgs_ror_word: "ROR orgs",
    class_fallback: "Class",
    schema_tag: "SCHEMA",
    real_tag: "REAL",
    attrs_provenance: "Attributes & Provenance",
    relations: "Relations",
    cypher_query_lbl: "Cypher Query",
    clear_to_return: "click \"Clear filter\" to return",
    showing_prefix: "Showing 80 of",
    use_search_above: "use search above",
    switch_to_light: "Switch to light mode",
    switch_to_dark: "Switch to dark mode",
    chip_hal: "Base + Domains",
    chip_orcid: "Person / ID",
    chip_oalex: "Call for Project + PI",
    chip_oaire: "Project",
    chip_ror: "Organizations",
    chip_scanr: "Patents/SIREN"
  },
  ar: {
    workspace: "تصفح الصفحات",
    tab_graph_full: "رسم بياني ثلاثي الأبعاد",
    tab_official: "المخطط",
    tab_instances: "البيانات الفعلية",
    tab_graph: "رسم بياني ثلاثي الأبعاد",
    graph_totals: "إحصائيات الرسم البياني",
    total_nodes_lbl: "العُقَد",
    total_edges_lbl: "العلاقات",
    classes_filter: "الفئات (إخفاء / إظهار)",
    individual_nodes: "عُقَد فردية",
    restore: "استعادة",
    search_node: "ابحث عن عقدة + Enter...",
    filter_node: "تصفية عقدة فردية...",
    labels_3d: "تسميات 3D",
    center: "توسيط",
    cypher_console: "وحدة تحكم Cypher",
    inspector: "الفاحص",
    canvas_hint: "اسحب: تدوير 3D • التمرير: تكبير • انقر على عقدة: فحص • انقر في الخلفية: إلغاء التحديد",
    cypher_dock_title: "وحدة تحكم Cypher",
    cypher_ready: "جاهز — اختر استعلاماً جاهزاً أو اكتب Cypher",
    cypher_running: "جارٍ التنفيذ في KuzuDB...",
    cypher_offline: "الخادم غير متصل — شغّل: uv run python -m src.api.server",
    hide: "إخفاء",
    run: "تنفيذ",
    filter_3d: "تصفية / تمييز الرسم البياني",
    clear_filter: "مسح التصفية",
    cypher_empty: "انقر على استعلام جاهز أو اضغط <strong>Ctrl + Enter</strong> للاستعلام من KuzuDB مباشرة.",
    no_results: "لم يتم إرجاع أي نتائج.",
    node_properties: "خصائص العقدة",
    source_lbl: "المصدر",
    hide_node: "إخفاء العقدة",
    show_node: "إظهار العقدة",
    isolate_1hop: "عزل الجيران",
    kuzu_attrs: "الخصائص في KuzuDB",
    connections: "الاتصالات",
    click_node_hint: "انقر على أي عقدة في الرسم البياني ثلاثي الأبعاد لفحص خصائصها.",
    nodes_word: "عقدة",
    edges_word: "علاقة",
    rows_word: "صف",
    classes_word: "فئة",
    relations_word: "علاقة",
    instances_word: "عنصر",
    persons_word: "باحث",
    domains_hal_word: "مجال HAL",
    orgs_ror_word: "مؤسسة ROR",
    class_fallback: "فئة",
    schema_tag: "المخطط",
    real_tag: "فعلي",
    attrs_provenance: "الخصائص والمصدر",
    relations: "العلاقات",
    cypher_query_lbl: "استعلام Cypher",
    clear_to_return: "انقر «مسح التصفية» للعودة",
    showing_prefix: "عرض 80 من",
    use_search_above: "استخدم البحث أعلاه",
    switch_to_light: "التبديل إلى الوضع الفاتح",
    switch_to_dark: "التبديل إلى الوضع الداكن",
    chip_hal: "الأساس + المجالات",
    chip_orcid: "الباحث / المعرّف",
    chip_oalex: "دعوة المشروع + المنسّق",
    chip_oaire: "المشروع",
    chip_ror: "المؤسسات",
    chip_scanr: "براءات/SIREN"
  }
};

let currentLang = localStorage.getItem("hybrid_rkg_lang") || "pt";
if (!I18N[currentLang]) currentLang = "pt";
const t = (key) => (I18N[currentLang] && I18N[currentLang][key]) || I18N.pt[key] || key;

function presetTitle(p) {
  if (currentLang === "fr" && p.title_fr) return p.title_fr;
  if (currentLang === "en" && p.title_en) return p.title_en;
  if (currentLang === "ar" && p.title_ar) return p.title_ar;
  return p.title;
}
function presetDesc(p) {
  if (currentLang === "fr" && p.desc_fr) return p.desc_fr;
  if (currentLang === "en" && p.desc_en) return p.desc_en;
  if (currentLang === "ar" && p.desc_ar) return p.desc_ar;
  return p.desc;
}

function applyLanguage(lang) {
  currentLang = lang;
  localStorage.setItem("hybrid_rkg_lang", lang);
  document.documentElement.lang = lang === "pt" ? "pt-BR" : lang;
  document.body.classList.toggle("rtl-text", lang === "ar");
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
  const themeBtn = document.getElementById("themeToggleBtn");
  if (themeBtn) themeBtn.title = isLightMode() ? t("switch_to_dark") : t("switch_to_light");
  const st = document.getElementById("cypherStatus");
  if (!st.classList.contains("ok") && !st.classList.contains("err")) {
    st.textContent = t("cypher_ready");
  }
  const data = Graph.graphData();
  const sp = document.getElementById("statsPill");
  if (sp) sp.textContent = `${data.nodes.length} ${t("nodes_word")} · ${data.links.length} ${t("edges_word")}`;
  renderPresetButtons();
  renderNodesChecklist();
  renderInspector();
  if (activeWorkspace !== "wsGraph") {
    renderUnifiedDiagram(false);
  }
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

let activeScope = "all"; // "all" (all 3 compact projects) | "toicar"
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

function isLightMode() {
  return document.body.classList.contains("light-mode");
}

function buildNodeMesh(n) {
  const style = COLORS[n.table] || { color: "#a1a1aa", size: 5.5 };
  const isSel = selectedNode && n.id === selectedNode.id;
  const light = isLightMode();
  const group = new THREE.Group();

  const mat = new THREE.MeshStandardMaterial({
    color: isSel ? (light ? "#111827" : "#f7f8f8") : style.color,
    roughness: 0.65,
    metalness: 0.06
  });
  const sphere = new THREE.Mesh(SHARED_SPHERE_GEOM, mat);
  sphere.scale.setScalar(style.size);
  group.add(sphere);

  const ringMat = new THREE.MeshBasicMaterial({
    color: light ? "#d66565" : "#f7f8f8",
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
    labelSprite.color = light
      ? (isSel ? "#111827" : "#1f2937")
      : (isSel ? "#ffffff" : "#d4d4d8");
    labelSprite.textHeight = n.table === "Project" ? 3.5 : 2.3;
    labelSprite.fontFace = "Inter, -apple-system, Segoe UI, sans-serif";
    labelSprite.fontWeight = (n.table === "Project" || isSel) ? "600" : "400";
    labelSprite.backgroundColor = light ? "rgba(255, 255, 255, 0.9)" : "rgba(8, 9, 10, 0.82)";
    labelSprite.borderColor = light
      ? (isSel ? "rgba(214, 101, 101, 0.7)" : "rgba(15, 23, 42, 0.16)")
      : (isSel ? "rgba(255, 255, 255, 0.45)" : "rgba(255, 255, 255, 0.1)");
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
  .nodeLabel(n => {
    const light = isLightMode();
    const bg = light ? "#ffffff" : "#16171a";
    const bd = light ? "rgba(15,23,42,0.16)" : "rgba(255,255,255,0.14)";
    const fg = light ? "#111827" : "#f7f8f8";
    return `
    <div style="background:${bg};border:1px solid ${bd};padding:6px 9px;border-radius:6px;font-size:12px;color:${fg};box-shadow:0 4px 12px rgba(0,0,0,0.15);">
      <strong style="color:${(COLORS[n.table]||{color:fg}).color};font-size:10px;text-transform:uppercase;letter-spacing:0.06em;">${n.table}</strong><br/>
      ${n.props.title || n.props.name || n.props.full_name || n.label}
    </div>
  `;
  })
  .linkCurvature(0.08)
  .linkColor(l => {
    const sid = typeof l.source === "object" ? l.source.id : l.source;
    const tid = typeof l.target === "object" ? l.target.id : l.target;
    const light = isLightMode();
    if (selectedNode && (sid === selectedNode.id || tid === selectedNode.id)) return light ? "#d66565" : "#e07a7a";
    return light ? "rgba(15, 23, 42, 0.22)" : "rgba(255, 255, 255, 0.14)";
  })
  .linkWidth(l => {
    const sid = typeof l.source === "object" ? l.source.id : l.source;
    const tid = typeof l.target === "object" ? l.target.id : l.target;
    return (selectedNode && (sid === selectedNode.id || tid === selectedNode.id)) ? 1.4 : 0.45;
  })
  .linkOpacity(0.8)
  .linkDirectionalArrowLength(2.6)
  .linkDirectionalArrowRelPos(1)
  .linkLabel(l => {
    const light = isLightMode();
    const bg = light ? "#ffffff" : "#16171a";
    const bd = light ? "rgba(15,23,42,0.16)" : "rgba(255,255,255,0.14)";
    const fg = light ? "#b93c3c" : "#f5b8b8";
    return `<span style="background:${bg};border:1px solid ${bd};padding:3px 7px;border-radius:5px;font-size:11px;color:${fg};">:${l.rel}</span>`;
  })
  .warmupTicks(120)
  .cooldownTicks(0)
  .onNodeDragEnd(node => { node.fx = node.x; node.fy = node.y; node.fz = node.z; })
  .onNodeClick(node => {
    selectedNode = rawNodeById.get(node.id) || node;
    refreshVisualsInPlace();
    renderInspector();
  })
  .onBackgroundClick(() => {
    if (!selectedNode) return;
    selectedNode = null;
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
  const light = isLightMode();
  meshRegistry.forEach((entry, id) => {
    const isSel = selectedNode && id === selectedNode.id;
    entry.sphere.material.color.set(isSel ? (light ? "#111827" : "#f7f8f8") : entry.baseColor);
    entry.ring.material.color.set(light ? "#d66565" : "#f7f8f8");
    entry.ring.material.opacity = isSel ? 0.85 : 0.0;
    if (entry.labelSprite) {
      entry.labelSprite.color = light
        ? (isSel ? "#111827" : "#1f2937")
        : (isSel ? "#ffffff" : "#d4d4d8");
    }
  });
  Graph.linkColor(Graph.linkColor()).linkWidth(Graph.linkWidth());
}

function rebuildGraph() {
  meshRegistry.clear();
  const data = getFilteredData();
  Graph.warmupTicks(data.nodes.length > 250 ? 25 : 90);
  Graph.graphData(data);
  const sp = document.getElementById("statsPill");
  if (sp) sp.textContent = `${data.nodes.length} ${t("nodes_word")} · ${data.links.length} ${t("edges_word")}`;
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
    ? `<div style="padding:6px 8px;font-size:10.5px;color:var(--text-muted);">${t("showing_prefix")} ${filtered.length} — ${t("use_search_above")}</div>`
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
  const qBanner = document.getElementById("cypherQuestionBanner");
  grid.innerHTML = "";
  PRESET_QUERIES.forEach((p, idx) => {
    const btn = document.createElement("button");
    btn.className = `preset-item${idx === activePresetIdx ? " active" : ""}`;
    btn.innerHTML = `<strong>${presetTitle(p)}</strong><span>${presetDesc(p)}</span>`;
    btn.onclick = () => {
      activePresetIdx = idx;
      renderPresetButtons();
      input.value = p.query;
      if (qBanner) qBanner.textContent = presetDesc(p);
      if (runCypherQueryFn) runCypherQueryFn();
    };
    grid.appendChild(btn);
  });
  if (qBanner && PRESET_QUERIES[activePresetIdx]) {
    qBanner.textContent = presetDesc(PRESET_QUERIES[activePresetIdx]);
  }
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
        if (activeWorkspace === "wsGraph") {
          activeScope = "all";
          const keep = new Set(matched);
          Object.keys(COLORS).forEach(tKey => activeTypes.add(tKey));
          hiddenNodeIds.clear();
          RAW_GRAPH.nodes.forEach(n => { if (!keep.has(n.id)) hiddenNodeIds.add(n.id); });
          selectedNode = rawNodeById.get(matched[0]) || selectedNode;
          rebuildGraph();
          setTimeout(() => Graph.zoomToFit(500, 40), 200);
        } else if (activeWorkspace === "wsInstances") {
          dCypherLayout = buildDynamicInstancesLayout(matched);
          dSelectedId = null;
          dHoveredId = null;
          renderProjectButtons();
          renderUnifiedDiagram(true);
        }
      }
    } catch (err) {
      statusEl.className = "dock-status err";
      statusEl.textContent = t("cypher_offline");
    }
  }
  runCypherQueryFn = runCypherQuery;

  document.getElementById("runCypherBtn").onclick = runCypherQuery;
  document.getElementById("clearCypherFilterBtn").onclick = () => {
    dCypherHighlightIds = null;
    dCypherLayout = null;
    if (activeWorkspace === "wsGraph") {
      Object.keys(COLORS).forEach(tKey => activeTypes.add(tKey));
      activeTypes.delete("Affiliation");
      hiddenNodeIds.clear();
      rebuildGraph();
      setTimeout(() => Graph.zoomToFit(500, 35), 180);
    } else {
      dSelectedId = null;
      renderProjectButtons();
      renderUnifiedDiagram(true);
    }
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

function syncEdgeHandles() {
  const leftEl = document.getElementById("leftRail");
  const leftCollapsed = leftEl.classList.contains("collapsed");
  const leftBtn = document.getElementById("expandLeftBtn");
  leftBtn.classList.toggle("is-collapsed", leftCollapsed);
  leftBtn.style.left = leftCollapsed ? "0px" : `${leftEl.offsetWidth || 244}px`;
  leftBtn.textContent = leftCollapsed ? "›" : "‹";

  const rightEl = activeWorkspace === "wsGraph"
    ? document.getElementById("rightInspector")
    : document.getElementById("diagramInspector");
  const rightCollapsed = rightEl.classList.contains("collapsed");
  const rightBtn = document.getElementById("expandRightBtn");
  rightBtn.classList.toggle("is-collapsed", rightCollapsed);
  rightBtn.style.right = rightCollapsed ? "0px" : `${rightEl.offsetWidth || 315}px`;
  rightBtn.textContent = rightCollapsed ? "‹" : "›";

  const canCypher = (activeWorkspace === "wsGraph" || activeWorkspace === "wsInstances");
  const dockCollapsed = document.getElementById("cypherDock").classList.contains("collapsed");
  document.getElementById("expandCypherBtn").classList.toggle("visible", canCypher && dockCollapsed);
}

function toggleLeftRail() {
  document.getElementById("leftRail").classList.toggle("collapsed");
  syncEdgeHandles();
  setTimeout(() => { handleResize(); if (activeWorkspace !== "wsGraph") fitDiagramToStage(); }, 180);
}

function toggleRightInspector() {
  const rightEl = activeWorkspace === "wsGraph"
    ? document.getElementById("rightInspector")
    : document.getElementById("diagramInspector");
  rightEl.classList.toggle("collapsed");
  syncEdgeHandles();
  setTimeout(() => { handleResize(); if (activeWorkspace !== "wsGraph") fitDiagramToStage(); }, 180);
}
window.toggleRightInspector = toggleRightInspector;

function toggleCypherDock() {
  if (activeWorkspace === "wsOfficial") return;
  document.getElementById("cypherDock").classList.toggle("collapsed");
  syncEdgeHandles();
  setTimeout(() => { handleResize(); if (activeWorkspace === "wsInstances") fitDiagramToStage(); }, 180);
}

document.getElementById("expandLeftBtn").onclick = toggleLeftRail;
document.getElementById("expandRightBtn").onclick = toggleRightInspector;
document.getElementById("closeDockBtn").onclick = toggleCypherDock;
document.getElementById("expandCypherBtn").onclick = toggleCypherDock;

window.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "j") {
    e.preventDefault();
    toggleCypherDock();
  }
});

// Populate total nodes & relations in Left Rail
document.getElementById("totalGraphNodes").textContent = GRAPH_STATS.nodes.toLocaleString();
document.getElementById("totalGraphEdges").textContent = GRAPH_STATS.edges.toLocaleString();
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
const SRC_COLOR = { HAL: "#ca8a04", ORCID: "#65a30d", OALEX: "#7c3aed", OAIRE: "#2563eb", ROR: "#ea580c", SCANR: "#16a34a" };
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
let dCypherHighlightIds = null;
let dCypherLayout = null;
let dPanX = 0, dPanY = 0, dScale = 1;
let dMaxX = 1660, dMaxY = 960;
let dPanning = false, dStartX = 0, dStartY = 0;
const dNodeEls = new Map();
const dEdgeEls = new Map();

document.getElementById("projCountBadge").textContent = String(
  (DIAGRAMS_DATA.projects || []).filter(p => p.reference !== "ALL_LINKED").length
);

function buildDynamicInstancesLayout(matchedIds) {
  const idSet = new Set(matchedIds);
  const matchedNodes = RAW_GRAPH.nodes.filter(n => idSet.has(n.id));
  const COL_X = {
    Journal: 30, Conference: 30, Book: 30,
    JournalArticle: 345, ConferencePaper: 345, BookChapter: 345, Publication: 345, Patent: 345,
    CallForProject: 690, Project: 690, Domain: 690,
    Affiliation: 1035,
    Author: 1365, Person: 1365,
    University: 1705, Laboratory: 1705, Company: 1705, FundingAgency: 1705, Organization: 1705
  };
  const colY = {};
  const nodes = [];
  const pos = new Map();

  const shortStr = (v, m = 28) => { const s = String(v ?? "—"); return s.length <= m ? s : s.slice(0, m - 1) + "…"; };

  matchedNodes.forEach(rn => {
    const tbl = rn.table;
    const x = COL_X[tbl] ?? 690;
    const y = colY[x] ?? 35;
    const p = rn.props || {};
    const src = rn.source || "HAL";
    const attrs = Object.entries(p)
      .filter(([k, v]) => k !== "id" && k !== "source" && k !== "abstract" && k !== "summary" && v !== "" && v !== null && v !== undefined)
      .slice(0, 4)
      .map(([k, v]) => ({ k, v: shortStr(v, 26), src, api: `${tbl}.${k}` }));
    if (attrs.length === 0) attrs.push({ k: "id", v: shortStr(rn.id, 26), src, api: `${tbl}.id` });
    const w = 265;
    const h = Math.max(82, 40 + attrs.length * 17 + 8);
    const stroke = (COLORS[tbl] || { color: "#e07a7a" }).color;
    const classLabel = tbl === "CallForProject" ? "Call for Project" : tbl;
    nodes.push({
      id: rn.id,
      classLabel,
      label: `${classLabel}: ${shortStr(rn.label, 22)}`,
      x, y, w, h, stroke,
      desc: `Instância retornada dinamicamente pela consulta Cypher (${tbl}).`,
      attrs
    });
    pos.set(rn.id, { x, y, w, h });
    colY[x] = y + h + 22;
  });

  const edges = [];
  const seenE = new Set();
  RAW_GRAPH.edges.forEach(e => {
    if (!pos.has(e.source) || !pos.has(e.target)) return;
    const sig = `${e.source}|${e.target}|${e.rel}`;
    if (seenE.has(sig)) return;
    seenE.add(sig);
    const a = pos.get(e.source), b = pos.get(e.target);
    const cx1 = a.x + a.w / 2, cy1 = a.y + a.h / 2;
    const cx2 = b.x + b.w / 2, cy2 = b.y + b.h / 2;
    let path, lx, ly;
    if (Math.abs(cx1 - cx2) < 40) {
      const sx = a.x + a.w - 18, sy = cy2 > cy1 ? a.y + a.h : a.y;
      const tx = b.x + b.w - 18, ty = cy2 > cy1 ? b.y : b.y + b.h;
      const mx = sx + 28;
      path = `M ${sx} ${sy} C ${mx} ${sy}, ${mx} ${ty}, ${tx} ${ty}`;
      lx = mx + 6; ly = (sy + ty) / 2;
    } else if (cx2 > cx1) {
      const sx = a.x + a.w, sy = cy1, tx = b.x, ty = cy2;
      const dx = Math.max(40, (tx - sx) * 0.45);
      path = `M ${sx} ${sy} C ${sx + dx} ${sy}, ${tx - dx} ${ty}, ${tx} ${ty}`;
      lx = (sx + tx) / 2; ly = (sy + ty) / 2;
    } else {
      const sx = a.x, sy = cy1, tx = b.x + b.w, ty = cy2;
      const dx = Math.max(40, (sx - tx) * 0.45);
      path = `M ${sx} ${sy} C ${sx - dx} ${sy}, ${tx + dx} ${ty}, ${tx} ${ty}`;
      lx = (sx + tx) / 2; ly = (sy + ty) / 2;
    }
    edges.push({ from: e.source, to: e.target, label: e.rel, sub: e.rel === "SUBDOMAIN_OF", path, lx, ly });
  });

  return {
    reference: "CYPHER_DYNAMIC",
    acronym: "Consulta Cypher",
    nodes,
    edges,
    isDynamicCypher: true
  };
}

function currentDiagramData() {
  if (activeWorkspace === "wsOfficial") return DIAGRAMS_DATA.official;
  if (dCypherLayout) return dCypherLayout;
  const projs = DIAGRAMS_DATA.projects || [];
  return projs[activeProjIdx] || DIAGRAMS_DATA.official;
}

function renderProjectButtons() {
  // Project filter pills removed from Real Instances header (always opens unified view + Cypher)
}

function updateDiagramHighlights() {
  const data = currentDiagramData();
  const focusId = dHoveredId;
  const cyHits = (activeWorkspace === "wsInstances" && dCypherHighlightIds && dCypherHighlightIds.size > 0) ? dCypherHighlightIds : null;
  data.edges.forEach((e, idx) => {
    const g = dEdgeEls.get(idx);
    if (!g) return;
    let dimmed = false;
    if (focusId) dimmed = !(e.from === focusId || e.to === focusId);
    else if (cyHits) dimmed = !(cyHits.has(e.from) || cyHits.has(e.to));
    g.classList.toggle("dimmed", dimmed);
  });
  data.nodes.forEach(n => {
    const g = dNodeEls.get(n.id);
    if (!g) return;
    let dimmed = false;
    if (focusId) {
      const connected = n.id === focusId ||
        data.edges.some(e => (e.from === focusId && e.to === n.id) || (e.to === focusId && e.from === n.id));
      dimmed = !connected;
    } else if (cyHits) {
      dimmed = !cyHits.has(n.id);
    }
    g.classList.toggle("dimmed", dimmed);
    g.classList.toggle("selected", n.id === dSelectedId);
    g.classList.toggle("cypher-hit", Boolean(cyHits && cyHits.has(n.id)));
  });
}

function renderDiagramInspector() {
  const data = currentDiagramData();
  const node = data.nodes.find(n => n.id === dSelectedId) || data.nodes[0];
  if (!node) { dInspector.innerHTML = ""; return; }
  const rels = data.edges.filter(e => e.from === node.id || e.to === node.id);
  dInspector.innerHTML = `
    <div class="insp-top">
      <span>${node.classLabel || t("class_fallback")}</span>
      <span class="count-tag">${activeWorkspace === "wsOfficial" ? t("schema_tag") : t("real_tag")}</span>
    </div>
    <div class="insp-hero">
      <div class="insp-class">${node.id}</div>
      <div class="insp-title">${node.label}</div>
      <div style="font-size:12px;color:var(--text-secondary);margin-top:6px;line-height:1.45;">${node.desc || ""}</div>
    </div>
    <div class="insp-scroll">
      <div class="sec-label">${t("attrs_provenance")} (${node.attrs.length})</div>
      <div class="kv-list">
        ${node.attrs.map(a => `
          <div class="kv-row">
            <div class="kv-k" style="display:flex;justify-content:space-between;align-items:center;">
              <span style="color:var(--text-primary);font-weight:600;">${a.k}</span>
              <span class="badge-src badge-${a.src}">${a.src}</span>
            </div>
            <div class="kv-v" style="margin-top:2px;">${a.v}</div>
            <div style="font-family:var(--font-mono);font-size:10px;color:var(--accent-tint);margin-top:2px;">${a.api}</div>
          </div>
        `).join("")}
      </div>
      <div class="sec-label">${t("relations")} (${rels.length})</div>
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

  let maxX = activeWorkspace === "wsOfficial" ? 1960 : 1660;
  let maxY = activeWorkspace === "wsOfficial" ? 940 : 960;
  data.nodes.forEach(n => {
    if (n.x + n.w + 40 > maxX) maxX = n.x + n.w + 40;
    if (n.y + n.h + 50 > maxY) maxY = n.y + n.h + 50;
  });
  dMaxX = maxX;
  dMaxY = maxY;

  const pill = document.getElementById("diagramSummaryPill");
  if (activeWorkspace === "wsOfficial") {
    pill.textContent = `${data.nodes.length} ${t("classes_word")} · ${data.edges.length} ${t("relations_word")} · HAL-First + Call for Project`;
  } else if (data.isDynamicCypher) {
    pill.textContent = `${t("cypher_query_lbl")}: ${data.nodes.length} ${t("instances_word")} · ${data.edges.length} ${t("relations_word")} (${t("clear_to_return")})`;
  } else if (data.summary) {
    const s = data.summary;
    const pubNote = s.publications < s.publications_total ? `${s.publications}/${s.publications_total} pubs` : `${s.publications} pubs`;
    pill.textContent = `${data.acronym}: ${s.authors} ${t("persons_word")} · ${pubNote} · ${s.domains} ${t("domains_hal_word")} · ${s.organizations} ${t("orgs_ror_word")}`;
  }

  const light = isLightMode();
  const subMarkerPath = document.querySelector("#da-sub path");
  if (subMarkerPath) {
    subMarkerPath.setAttribute("fill", light ? "#f4f5f7" : "#08090a");
    subMarkerPath.setAttribute("stroke", light ? "#475569" : "#cbd5e1");
  }
  const arrMarkerPath = document.querySelector("#da-arr path");
  if (arrMarkerPath) {
    arrMarkerPath.setAttribute("fill", light ? "#64748b" : "#94a3b8");
  }

  data.edges.forEach((e, idx) => {
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("class", "d-edge");
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("d", e.path);
    const edgeColor = e.sub ? (light ? "#64748b" : "#94a3b8") : (light ? "#7c8ba1" : "#64748b");
    p.setAttribute("stroke", edgeColor);
    p.setAttribute("stroke-width", "1.45");
    if (e.sub) p.setAttribute("stroke-dasharray", "5,4");
    p.setAttribute("marker-end", e.sub ? "url(#da-sub)" : "url(#da-arr)");
    g.appendChild(p);

    const w = e.label.length * 5.8 + 14;
    const r = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    r.setAttribute("x", e.lx - w / 2); r.setAttribute("y", e.ly - 8.5);
    r.setAttribute("width", w); r.setAttribute("height", 17); r.setAttribute("rx", 5);
    r.setAttribute("fill", light ? "#ffffff" : "#0b0c0e");
    r.setAttribute("stroke", light ? "rgba(15,23,42,0.18)" : "rgba(255,255,255,0.15)");
    r.setAttribute("stroke-width", "1");
    g.appendChild(r);

    const tx = document.createElementNS("http://www.w3.org/2000/svg", "text");
    tx.setAttribute("x", e.lx); tx.setAttribute("y", e.ly + 0.5);
    tx.setAttribute("text-anchor", "middle"); tx.setAttribute("dominant-baseline", "middle");
    tx.setAttribute("fill", light ? "#1e293b" : "#e2e8f0"); tx.setAttribute("font-size", "9.2"); tx.setAttribute("font-weight", "600");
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

    const stroke = n.stroke || "#e07a7a";
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", n.x); rect.setAttribute("y", n.y);
    rect.setAttribute("width", n.w); rect.setAttribute("height", n.h);
    rect.setAttribute("rx", 9); rect.setAttribute("fill", light ? "#ffffff" : "#111215");
    rect.setAttribute("stroke", stroke); rect.setAttribute("stroke-width", "1.5");
    rect.setAttribute("class", "box-rect");
    g.appendChild(rect);

    const hdr = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    hdr.setAttribute("x", n.x + 1); hdr.setAttribute("y", n.y + 1);
    hdr.setAttribute("width", n.w - 2); hdr.setAttribute("height", 27); hdr.setAttribute("rx", 8);
    hdr.setAttribute("fill", light ? "rgba(15,23,42,0.035)" : "rgba(255,255,255,0.045)");
    g.appendChild(hdr);

    const divLine = document.createElementNS("http://www.w3.org/2000/svg", "line");
    divLine.setAttribute("x1", n.x + 1); divLine.setAttribute("y1", n.y + 28);
    divLine.setAttribute("x2", n.x + n.w - 1); divLine.setAttribute("y2", n.y + 28);
    divLine.setAttribute("stroke", light ? "rgba(15,23,42,0.1)" : "rgba(255,255,255,0.08)");
    divLine.setAttribute("stroke-width", "1");
    g.appendChild(divLine);

    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot.setAttribute("cx", n.x + 12); dot.setAttribute("cy", n.y + 14.5); dot.setAttribute("r", 3.5);
    dot.setAttribute("fill", stroke);
    g.appendChild(dot);

    const ttl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    ttl.setAttribute("x", n.x + 21); ttl.setAttribute("y", n.y + 18);
    ttl.setAttribute("fill", light ? "#111827" : "#f7f8f8"); ttl.setAttribute("font-size", "11.2"); ttl.setAttribute("font-weight", "700");
    ttl.textContent = n.label;
    g.appendChild(ttl);

    const stepY = activeWorkspace === "wsOfficial" ? 18 : 17;
    const baseY = activeWorkspace === "wsOfficial" ? 45 : 44;
    const maxChars = Math.max(20, Math.floor((n.w - 58) / 5.5));
    n.attrs.forEach((a, idx) => {
      const ay = n.y + baseY + idx * stepY;
      const bg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      bg.setAttribute("x", n.x + 9); bg.setAttribute("y", ay - 9.5);
      bg.setAttribute("width", 36); bg.setAttribute("height", 13); bg.setAttribute("rx", 3.5);
      bg.setAttribute("fill", SRC_COLOR[a.src] || "#475569");
      g.appendChild(bg);

      const st = document.createElementNS("http://www.w3.org/2000/svg", "text");
      st.setAttribute("x", n.x + 27); st.setAttribute("y", ay - 2.5);
      st.setAttribute("text-anchor", "middle"); st.setAttribute("dominant-baseline", "middle");
      st.setAttribute("fill", "#fff"); st.setAttribute("font-size", "7.4"); st.setAttribute("font-weight", "700");
      st.textContent = a.src;
      g.appendChild(st);

      const kv = document.createElementNS("http://www.w3.org/2000/svg", "text");
      kv.setAttribute("x", n.x + 51); kv.setAttribute("y", ay);
      kv.setAttribute("fill", light ? "#374151" : "#cbd5e1"); kv.setAttribute("font-size", "9.6");
      const line = `${a.k}: ${a.v}`;
      kv.textContent = line.length > maxChars ? line.slice(0, maxChars - 1) + "…" : line;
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
  const showCypher = (wsId === "wsGraph" || wsId === "wsInstances");
  if (!showCypher) {
    document.getElementById("cypherDock").classList.add("collapsed");
  }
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
  syncEdgeHandles();
}

document.querySelectorAll("[data-ws]").forEach(btn => btn.onclick = () => switchWorkspace(btn.dataset.ws));
document.getElementById("navGraphTab").onclick = () => switchWorkspace("wsGraph");
document.getElementById("navOfficialTab").onclick = () => switchWorkspace("wsOfficial");
document.getElementById("navInstancesTab").onclick = () => switchWorkspace("wsInstances");

// Theme switcher (Dark mode by default, persisted in localStorage)
function applyTheme(theme) {
  const light = theme === "light";
  document.body.classList.toggle("light-mode", light);
  try { localStorage.setItem("edgewatch_theme", light ? "light" : "dark"); } catch {}
  const btn = document.getElementById("themeToggleBtn");
  if (btn) {
    btn.textContent = light ? "☾" : "☀";
    btn.title = light ? t("switch_to_dark") : t("switch_to_light");
  }
  Graph.backgroundColor(light ? "#f4f5f7" : "#08090a");
  Graph.linkColor(Graph.linkColor());
  meshRegistry.clear();
  Graph.nodeThreeObject(buildNodeMesh);
  if (activeWorkspace !== "wsGraph") {
    renderUnifiedDiagram(false);
  }
}

document.getElementById("themeToggleBtn").onclick = () => {
  applyTheme(isLightMode() ? "dark" : "light");
};

// Init
let savedTheme = "dark";
try { savedTheme = localStorage.getItem("edgewatch_theme") || "dark"; } catch {}
initCypherDock();
applyTheme(savedTheme);
rebuildGraph();
applyLanguage(currentLang);
syncEdgeHandles();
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
