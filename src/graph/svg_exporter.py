"""Export clean, publication-ready English SVG diagrams for sharing & presentations:
1. schema_en.svg                        — General Schema (HAL-first + Call for Project + awardsCall + hasResearchProduct)
2. real_instances_toicar_en.svg         — Clean 4-Tier Visual Architecture of ToICar (ZERO spaghetti lines)
3. real_instances_all_projects_en.svg   — Clean 3-Project Linked Portfolio (ToICar + PRETIV + TAURUS + Shared Researchers)
"""

from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Any

import kuzu

from src.config import DB_DIR, ROOT_DIR
from src.graph.official_exporter import OFFICIAL_SCHEMA, _fetch_edges, _fetch_nodes

DEFAULT_EXPORTS_DIR = ROOT_DIR / "docs" / "exports"

SRC_COLOR: dict[str, str] = {
    "HAL": "#ca8a04",
    "ORCID": "#65a30d",
    "OALEX": "#7c3aed",
    "OAIRE": "#2563eb",
    "ROR": "#ea580c",
    "SCANR": "#16a34a",
}


def _short(text: Any, max_len: int = 38) -> str:
    s = str(text or "")
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def _svg_open(w: int, h: int, title: str, subtitle: str) -> list[str]:
    header_h = 68
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        "<defs>",
        '  <pattern id="dotGrid" width="24" height="24" patternUnits="userSpaceOnUse">',
        '    <circle cx="1" cy="1" r="1" fill="rgba(255,255,255,0.05)" />',
        "  </pattern>",
        '  <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">',
        '    <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#94a3b8" />',
        "  </marker>",
        '  <marker id="arrRed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">',
        '    <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#e07a7a" />',
        "  </marker>",
        '  <marker id="subArr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#08090a" stroke="#cbd5e1" stroke-width="1.3" />',
        "  </marker>",
        "  <style>",
        '    text { font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }',
        "  </style>",
        "</defs>",
        f'<rect width="{w}" height="{h}" fill="#08090a" />',
        f'<rect width="{w}" height="{h}" fill="url(#dotGrid)" />',
        f'<rect x="0" y="0" width="{w}" height="{header_h}" fill="#0f1012" />',
        f'<line x1="0" y1="{header_h}" x2="{w}" y2="{header_h}" stroke="rgba(255,255,255,0.1)" stroke-width="1" />',
        '<rect x="24" y="19" width="30" height="30" rx="7" fill="#e07a7a" />',
        '<text x="39" y="39" text-anchor="middle" fill="#16090a" font-size="16" font-weight="800">E</text>',
        f'<text x="66" y="33" fill="#f7f8f8" font-size="16" font-weight="700">{escape(title)}</text>',
        f'<text x="66" y="51" fill="#8a8f98" font-size="11.5">{escape(subtitle)}</text>',
    ]
    # Source legend top-right
    legend = [("HAL", "HAL"), ("ORCID", "ORCID"), ("OALEX", "OpenAlex"), ("OAIRE", "OpenAIRE"), ("ROR", "ROR v2"), ("SCANR", "scanR")]
    lx = w - 24
    for code, lbl in reversed(legend):
        pw = int(len(lbl) * 6.5 + 48)
        lx -= pw + 8
        parts.append(f'<rect x="{lx}" y="23" width="{pw}" height="22" rx="11" fill="#16171a" stroke="rgba(255,255,255,0.1)" />')
        parts.append(f'<rect x="{lx + 5}" y="27" width="34" height="14" rx="4" fill="{SRC_COLOR[code]}" />')
        parts.append(f'<text x="{lx + 22}" y="37" text-anchor="middle" fill="#fff" font-size="8" font-weight="700">{code}</text>')
        parts.append(f'<text x="{lx + 44}" y="37.5" fill="#cbd5e1" font-size="10.5">{escape(lbl)}</text>')
    return parts


def _draw_section_band(parts: list[str], x: int, y: int, w: int, h: int, title: str, accent: str = "#e07a7a") -> None:
    parts.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="rgba(255,255,255,0.02)" '
        f'stroke="rgba(255,255,255,0.08)" stroke-width="1" />'
    )
    parts.append(f'<rect x="{x + 14}" y="{y + 11}" width="4" height="14" rx="2" fill="{accent}" />')
    parts.append(
        f'<text x="{x + 26}" y="{y + 22}" fill="#e2e8f0" font-size="11" font-weight="700" '
        f'letter-spacing="0.06em">{escape(title.upper())}</text>'
    )


def _draw_card(
    parts: list[str],
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    class_tag: str,
    title: str,
    stroke: str,
    rows: list[tuple[str, str, str]],
    pill_right: tuple[str, str] | None = None,
) -> None:
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#111215" stroke="{stroke}" stroke-width="1.5" />')
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="34" rx="9" fill="rgba(255,255,255,0.035)" />')
    parts.append(f'<text x="{x + 11}" y="{y + 14}" fill="{stroke}" font-size="9" font-weight="700" letter-spacing="0.05em">{escape(class_tag.upper())}</text>')
    parts.append(f'<text x="{x + 11}" y="{y + 28}" fill="#f7f8f8" font-size="11.5" font-weight="700">{escape(_short(title, int((w - 22) / 6.3)))}</text>')
    if pill_right:
        ptxt, pcol = pill_right
        pw = len(ptxt) * 6.2 + 14
        parts.append(f'<rect x="{x + w - pw - 8:.1f}" y="{y + 8}" width="{pw:.1f}" height="18" rx="9" fill="{pcol}" />')
        parts.append(f'<text x="{x + w - pw / 2 - 8:.1f}" y="{y + 20}" text-anchor="middle" fill="#111215" font-size="9" font-weight="800">{escape(ptxt)}</text>')

    max_chars = max(18, int((w - 60) / 5.4))
    for i, (src, k, v) in enumerate(rows):
        ry = y + 51 + i * 18
        if ry > y + h - 8:
            break
        bg = SRC_COLOR.get(src, "#475569")
        parts.append(f'<rect x="{x + 10}" y="{ry - 10}" width="34" height="13" rx="3" fill="{bg}" />')
        parts.append(f'<text x="{x + 27}" y="{ry - 0.8}" text-anchor="middle" fill="#fff" font-size="7.5" font-weight="700">{escape(src)}</text>')
        parts.append(f'<text x="{x + 50}" y="{ry}" fill="#94a3b8" font-size="9.8" font-weight="600">{escape(k)}:</text>')
        k_off = x + 54 + len(k) * 5.7
        rem_chars = max(10, int((x + w - 10 - k_off) / 5.4))
        parts.append(f'<text x="{k_off:.1f}" y="{ry}" fill="#e2e8f0" font-size="9.8">{escape(_short(v, rem_chars))}</text>')


def _draw_edge(
    parts: list[str],
    d: str,
    label: str,
    lx: float,
    ly: float,
    *,
    color: str = "#64748b",
    dashed: bool = False,
    marker: str = "arr",
) -> None:
    dash = ' stroke-dasharray="5,4"' if dashed else ""
    parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.5"{dash} marker-end="url(#{marker})" />')
    if label:
        bw = len(label) * 5.7 + 12
        parts.append(f'<rect x="{lx - bw / 2:.1f}" y="{ly - 8.5:.1f}" width="{bw:.1f}" height="17" rx="4" fill="#0b0c0e" stroke="{color}" stroke-width="0.9" />')
        parts.append(f'<text x="{lx:.1f}" y="{ly + 3.2:.1f}" text-anchor="middle" fill="#f1f5f9" font-size="9.2" font-weight="600">{escape(label)}</text>')


def render_official_schema_svg() -> str:
    """Render the General Schema in English."""
    nodes = OFFICIAL_SCHEMA["nodes"]
    edges = OFFICIAL_SCHEMA["edges"]
    header_h = 68
    pad = 36
    max_x = max(1950, max(n["x"] + n["w"] for n in nodes) + pad)
    max_y = max(935, max(n["y"] + n["h"] for n in nodes) + pad)
    w, h = int(max_x + pad), int(max_y + header_h + pad)
    parts = _svg_open(
        w,
        h,
        "EdgeWatch — Schema (HAL Open Science Base)",
        f"{len(nodes)} classes · {len(edges)} relations · Project -[:hasParticipant]-> Person-Affiliation -[:hasOrganization]-> Organization",
    )
    parts.append(f'<g transform="translate({pad}, {header_h + 14})">')
    for e in edges:
        is_sub = bool(e.get("sub"))
        _draw_edge(
            parts,
            e["path"],
            e["label"],
            float(e["lx"]),
            float(e["ly"]),
            color="#94a3b8" if is_sub else "#64748b",
            dashed=is_sub,
            marker="subArr" if is_sub else "arr",
        )
    for n in nodes:
        x, y, nw, nh = n["x"], n["y"], n["w"], n["h"]
        stroke = n.get("stroke", "#e07a7a")
        parts.append(f'<rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="9" fill="#111215" stroke="{stroke}" stroke-width="1.5" />')
        parts.append(f'<rect x="{x + 1}" y="{y + 1}" width="{nw - 2}" height="27" rx="8" fill="rgba(255,255,255,0.045)" />')
        parts.append(f'<line x1="{x + 1}" y1="{y + 28}" x2="{x + nw - 1}" y2="{y + 28}" stroke="rgba(255,255,255,0.08)" stroke-width="1" />')
        parts.append(f'<circle cx="{x + 12}" cy="{y + 14.5}" r="3.5" fill="{stroke}" />')
        parts.append(f'<text x="{x + 21}" y="{y + 18}" fill="#f7f8f8" font-size="11.2" font-weight="700">{escape(n["label"])}</text>')
        max_chars = max(20, int((nw - 58) / 5.5))
        for idx, attr in enumerate(n.get("attrs") or []):
            ay = y + 45 + idx * 18
            src = str(attr.get("src") or "HAL")
            bg = SRC_COLOR.get(src, "#475569")
            line = _short(f"{attr.get('k')}: {attr.get('v')}", max_chars)
            parts.append(f'<rect x="{x + 9}" y="{ay - 9.5:.1f}" width="36" height="13" rx="3.5" fill="{bg}" />')
            parts.append(f'<text x="{x + 27}" y="{ay - 0.5:.1f}" text-anchor="middle" fill="#fff" font-size="7.4" font-weight="700">{escape(src)}</text>')
            parts.append(f'<text x="{x + 51}" y="{ay}" fill="#cbd5e1" font-size="9.6">{escape(line)}</text>')
    parts.append("</g></svg>")
    return "\n".join(parts)


def render_toicar_clean_svg(conn: kuzu.Connection) -> str:
    """Clean 4-tier executive architecture SVG for ToICar (ANR-21-CE33-0012) — zero crossing spaghetti."""
    anr = "ANR-21-CE33-0012"
    proj_id = f"project:{anr}"
    cfp_id = f"cfp:{anr}"

    proj = next(p for p in _fetch_nodes(conn, "Project") if p["id"] == proj_id)
    cfp = next(c for c in _fetch_nodes(conn, "CallForProject") if c["id"] == cfp_id)
    all_orgs: dict[str, tuple[str, dict[str, Any]]] = {}
    for otbl in ("University", "Laboratory", "FundingAgency", "Company", "Organization"):
        for o in _fetch_nodes(conn, otbl):
            all_orgs[o["id"]] = (otbl, o)

    all_pubs: dict[str, tuple[str, dict[str, Any]]] = {}
    for ptbl in ("JournalArticle", "ConferencePaper", "BookChapter", "Publication"):
        for p in _fetch_nodes(conn, ptbl):
            all_pubs[p["id"]] = (ptbl, p)

    journals = {n["id"]: n for n in _fetch_nodes(conn, "Journal")}
    confs = {n["id"]: n for n in _fetch_nodes(conn, "Conference")}
    domains = {n["id"]: n for n in _fetch_nodes(conn, "Domain")}
    authors = {n["id"]: n for n in _fetch_nodes(conn, "Author")}
    affs = _fetch_nodes(conn, "Affiliation")

    e_has_rp = _fetch_edges(conn, "HAS_RESEARCH_PRODUCT")
    e_pub_in = dict((a, b) for a, b, _ in _fetch_edges(conn, "PUBLISHED_IN"))
    e_pres_at = dict((a, b) for a, b, _ in _fetch_edges(conn, "PRESENTED_AT"))
    e_covers = _fetch_edges(conn, "COVERS_DOMAIN")
    e_subdom = _fetch_edges(conn, "SUBDOMAIN_OF")
    e_authored = _fetch_edges(conn, "AUTHORED")

    pub_ids = sorted(
        [b for a, b, _ in e_has_rp if a == proj_id and b in all_pubs],
        key=lambda pid: str(all_pubs[pid][1].get("publication_date") or ""),
        reverse=True,
    )
    pub_set = set(pub_ids)

    # Authors & affiliations for ToICar
    toicar_author_ids = sorted({a for a, b, _ in e_authored if b in pub_set and a in authors})
    aff_by_aut: dict[str, list[dict[str, Any]]] = {}
    for af in affs:
        if af.get("publication_id") in pub_set and af.get("author_id") in authors:
            aff_by_aut.setdefault(af["author_id"], []).append(af)
    sorted_authors = sorted(
        [authors[aid] for aid in toicar_author_ids],
        key=lambda a: (0 if any(x.get("role") == "leader" for x in aff_by_aut.get(a["id"], [])) else 1, a["full_name"]),
    )

    # Domains for ToICar
    pub_dom_counts: dict[str, int] = {}
    dom_ids: set[str] = set()
    for a, b, _ in e_covers:
        if a in pub_set and b in domains:
            dom_ids.add(b)
            pub_dom_counts[b] = pub_dom_counts.get(b, 0) + 1
    parent_map: dict[str, str] = {}
    for a, b, _ in e_subdom:
        if a in dom_ids and b in domains:
            dom_ids.add(b)
            parent_map[a] = b

    W, H = 1600, 1260
    parts = _svg_open(
        W,
        H,
        "EdgeWatch — Real Instances Case Study: ToICar (ANR-21-CE33-0012)",
        f"1 Project · 1 Call for Project · {len(pub_ids)} Research Products · {len(sorted_authors)} Person-Affiliations -> Persons · {len(dom_ids)} HAL Domains · 4 ROR Organizations",
    )

    # ---- TIER 1: FUNDING, PROJECT & ORGANIZATIONS (y = 88..316) ----
    _draw_section_band(parts, 24, 88, W - 48, 226, "1. Funding Governance, Project & ROR Organizations", "#e07a7a")

    anr_org = all_orgs.get("org:ror:00rbzpz17", ("FundingAgency", {}))[1]
    utc_org = all_orgs.get("org:ror:04y5kwa70", ("University", {}))[1]
    lab_org = all_orgs.get("org:ror:0075hvk77", ("Laboratory", {}))[1]

    # Left to right: ANR -> CallForProject -> Project <- UTC <- Heudiasyc
    _draw_card(
        parts, 44, 158, 235, 134, class_tag="Funding Agency", title=anr_org.get("acronym") or "ANR", stroke="#f59e0b",
        rows=[
            ("ROR", "name", anr_org.get("name", "ANR")),
            ("ROR", "ror", "ror:00rbzpz17"),
            ("ROR", "city", f"{anr_org.get('city', 'Paris')} / FR"),
        ],
    )
    _draw_card(
        parts, 355, 158, 265, 134, class_tag="Call for Project", title=cfp.get("reference", anr), stroke="#c084fc",
        rows=[
            ("OALEX", "awardId", cfp.get("openalex_award_id", "")),
            ("OALEX", "scheme", cfp.get("scheme", "")),
            ("OALEX", "amount", f"{cfp.get('amount', 0):,.0f} {cfp.get('currency', 'EUR')}"),
            ("OALEX", "start", cfp.get("start_date", "")),
        ],
    )
    _draw_card(
        parts, 700, 158, 275, 134, class_tag="Project", title=proj.get("acronym", "ToICar"), stroke="#e07a7a",
        rows=[
            ("OAIRE", "ref", proj.get("reference", "")),
            ("OAIRE", "title", proj.get("title", "")),
            ("OAIRE", "start", proj.get("start_date", "")),
            ("OALEX", "leader", "Joelle Al Hage"),
        ],
    )
    _draw_card(
        parts, 1050, 158, 225, 134, class_tag="University", title=utc_org.get("acronym") or "UTC", stroke="#f97316",
        rows=[
            ("ROR", "name", utc_org.get("name", "UTC")),
            ("ROR", "ror", "ror:04y5kwa70"),
            ("ROR", "city", f"{utc_org.get('city', 'Compiègne')} / FR"),
        ],
    )
    _draw_card(
        parts, 1355, 158, 205, 134, class_tag="Laboratory", title=lab_org.get("acronym") or "Heudiasyc", stroke="#84cc16",
        rows=[
            ("ROR", "name", lab_org.get("name", "Heudiasyc")),
            ("ROR", "ror", "ror:0075hvk77"),
            ("ROR", "tutelles", "UTC & CNRS"),
        ],
    )

    _draw_edge(parts, "M 279 225 L 355 225", "awardsCall", 317, 210, color="#c084fc")
    _draw_edge(parts, "M 620 225 L 700 225", "fundsProject", 660, 210, color="#e07a7a", marker="arrRed")
    _draw_edge(parts, "M 1050 225 L 975 225", "hasProject", 1012, 210, color="#f97316")
    _draw_edge(parts, "M 1355 225 L 1275 225", "associatedWith", 1315, 210, color="#84cc16")
    # Clean top rail: Call for Project -> Laboratory (awardsOrganization)
    _draw_edge(
        parts,
        "M 487 158 L 487 132 Q 487 126 493 126 L 1451 126 Q 1457 126 1457 132 L 1457 158",
        "awardsOrganization",
        972,
        126,
        color="#c084fc",
    )

    # ---- TIER 2: 5 RESEARCH PRODUCTS + THEIR VENUES (y = 348..672) ----
    _draw_section_band(parts, 24, 348, W - 48, 320, "2. Research Products (HAL Open Science) & Publication Venues", "#fb7185")

    # Clean orthogonal bus from Project (837, 292) down to the 5 paper cards
    parts.append('<path d="M 837 292 L 837 380" fill="none" stroke="#e07a7a" stroke-width="1.6" />')
    parts.append('<rect x="778" y="320" width="118" height="17" rx="4" fill="#0b0c0e" stroke="#e07a7a" stroke-width="0.9" />')
    parts.append('<text x="837" y="331.5" text-anchor="middle" fill="#f8d4d4" font-size="9.2" font-weight="700">hasResearchProduct</text>')

    col_w = 290
    gap = 18
    start_x = 44
    centers = [start_x + i * (col_w + gap) + col_w / 2 for i in range(len(pub_ids))]
    if len(centers) >= 2:
        parts.append(f'<path d="M {centers[0]:.1f} 380 L {centers[-1]:.1f} 380" fill="none" stroke="#e07a7a" stroke-width="1.4" />')

    for i, pid in enumerate(pub_ids):
        ptbl, p = all_pubs[pid]
        px = start_x + i * (col_w + gap)
        cx = px + col_w / 2
        parts.append(f'<path d="M {cx:.1f} 380 L {cx:.1f} 398" fill="none" stroke="#e07a7a" stroke-width="1.4" marker-end="url(#arrRed)" />')

        p_color = "#fb7185" if ptbl == "JournalArticle" else "#e5484d"
        _draw_card(
            parts, px, 398, col_w, 128, class_tag=ptbl, title=p.get("title", ""), stroke=p_color,
            rows=[
                ("HAL", "date", p.get("publication_date", "—")),
                ("HAL", "doi", p.get("doi") or "—"),
                ("HAL", "uri", str(p.get("uri") or "").replace("https://hal.science/", "hal:")),
                ("HAL", "lang", p.get("language") or "en"),
            ],
        )

        # Venue card directly below its publication (straight vertical arrow!)
        if pid in e_pub_in and e_pub_in[pid] in journals:
            j = journals[e_pub_in[pid]]
            _draw_edge(parts, f"M {cx:.1f} 526 L {cx:.1f} 558", "publishedIn", cx, 542, color="#cbd5e1")
            _draw_card(
                parts, px, 558, col_w, 92, class_tag="Journal", title=j.get("title", ""), stroke="#cbd5e1",
                rows=[
                    ("HAL", "issn", j.get("issn") or "—"),
                    ("HAL", "publisher", j.get("publisher") or "—"),
                ],
            )
        elif pid in e_pres_at and e_pres_at[pid] in confs:
            cf = confs[e_pres_at[pid]]
            _draw_edge(parts, f"M {cx:.1f} 526 L {cx:.1f} 558", "presentedAt", cx, 542, color="#a1a1aa")
            _draw_card(
                parts, px, 558, col_w, 92, class_tag="Conference", title=cf.get("title", ""), stroke="#a1a1aa",
                rows=[
                    ("HAL", "start", cf.get("start_date") or "—"),
                    ("HAL", "country", cf.get("country") or "—"),
                ],
            )

    # ---- TIER 3: EXPLICIT PERSON - AFFILIATION -> PERSON (y = 696..1068) ----
    _draw_section_band(parts, 24, 696, W - 48, 368, "3. Project -[:hasParticipant]-> & Publication -[:hasAuthor]-> Person - Affiliation -[:hasPerson]-> Person / -[:hasOrganization]-> Organization", "#2dd4bf")

    # Clean bus from Tier 1/2 down to the 5 Person - Affiliation cards
    parts.append('<path d="M 800 668 L 800 726" fill="none" stroke="#2dd4bf" stroke-width="1.5" />')
    parts.append('<rect x="700" y="674" width="200" height="17" rx="4" fill="#0b0c0e" stroke="#2dd4bf" stroke-width="0.9" />')
    parts.append('<text x="800" y="685.5" text-anchor="middle" fill="#ccfbf1" font-size="9.2" font-weight="700">hasParticipant / hasAuthor</text>')
    aut_centers = [start_x + i * (col_w + gap) + col_w / 2 for i in range(min(5, len(sorted_authors)))]
    if len(aut_centers) >= 2:
        parts.append(f'<path d="M {aut_centers[0]:.1f} 726 L {aut_centers[-1]:.1f} 726" fill="none" stroke="#2dd4bf" stroke-width="1.4" />')

    for i, aut in enumerate(sorted_authors[:5]):
        ax = start_x + i * (col_w + gap)
        cx = ax + col_w / 2
        a_affs = aff_by_aut.get(aut["id"], [])
        role = "leader" if any(x.get("role") == "leader" for x in a_affs) else "member"
        dates = sorted({str(x.get("affiliation_date") or "") for x in a_affs if x.get("affiliation_date")})
        span = f"{dates[0]} -> {dates[-1]}" if len(dates) > 1 else (dates[0] if dates else "—")
        n_pubs_aut = len({x.get("publication_id") for x in a_affs})
        org_acrs = sorted({
            all_orgs[x["organization_id"]][1].get("acronym") or _short(all_orgs[x["organization_id"]][1].get("name"), 10)
            for x in a_affs
            if x.get("organization_id") in all_orgs
        })
        pill = ("LEADER", "#e07a7a") if role == "leader" else ("MEMBER", "#2dd4bf")

        parts.append(f'<path d="M {cx:.1f} 726 L {cx:.1f} 744" fill="none" stroke="#2dd4bf" stroke-width="1.4" marker-end="url(#arr)" />')

        ranks = sorted({int(x.get("author_rank") or 0) for x in a_affs if x.get("author_rank")})
        rank_str = ", ".join(f"#{r}" for r in ranks) if ranks else "—"
        # Card A: Person - Affiliation (explicit contextual class!)
        _draw_card(
            parts, ax, 744, col_w, 126, class_tag="Person - Affiliation", title=f"{aut.get('full_name', '')}",
            stroke="#2dd4bf",
            pill_right=pill,
            rows=[
                ("OALEX" if role == "leader" else "HAL", "role", role),
                ("HAL", "authorRank", rank_str),
                ("HAL", "dates", f"{span} ({n_pubs_aut} pubs)"),
                ("ROR", "hasOrganization", f"-> {', '.join(org_acrs) or '—'}"),
            ],
        )

        # Explicit arrow: Person - Affiliation -[:hasPerson]-> Person
        _draw_edge(parts, f"M {cx:.1f} 870 L {cx:.1f} 912", "hasPerson", cx, 891, color="#14b8a6")

        # Card B: Person (Author) (explicit person class!)
        _draw_card(
            parts, ax, 912, col_w, 130, class_tag="Person (Author)", title=aut.get("full_name", ""),
            stroke="#e07a7a" if role == "leader" else "#14b8a6",
            rows=[
                ("ORCID" if aut.get("orcid_id") else "HAL", "orcidId", aut.get("orcid_id") or "—"),
                ("HAL", "idHal", aut.get("id_hal") or "—"),
                ("ROR", "hasMember", f"<- {', '.join(org_acrs) or '—'}"),
                ("HAL", "domain", "hasResearchDomain -> HAL"),
            ],
        )

    # ---- TIER 4: HAL DOMAIN HIERARCHY (y = 1090..1240) ----
    _draw_section_band(parts, 24, 1090, W - 48, 150, "4. Scientific Domains — Official HAL Hierarchy", "#818cf8")
    _draw_edge(parts, "M 418 1064 L 418 1132", "hasResearchDomain", 418, 1078, color="#818cf8")
    _draw_edge(parts, "M 1193 1064 L 1193 1132", "hasDomain", 1193, 1078, color="#818cf8")

    # Render child -> parent pairs cleanly side-by-side
    pairs = [(c, p) for c, p in sorted(parent_map.items())]
    for idx, (cid, pid_dom) in enumerate(pairs[:2]):
        bx = 44 + idx * 775
        cdom = domains[cid]
        pdom = domains[pid_dom]
        ccode = cid.replace("domain:hal:", "")
        pcode = pid_dom.replace("domain:hal:", "")
        _draw_card(
            parts, bx, 1132, 330, 90, class_tag="HAL Subdomain (Level 1)", title=f"{ccode} ({pub_dom_counts.get(cid, 0)} pubs)",
            stroke="#818cf8",
            rows=[
                ("HAL", "name", cdom.get("name", "")),
                ("HAL", "scheme", "HAL Open Science"),
            ],
        )
        _draw_card(
            parts, bx + 425, 1132, 325, 90, class_tag="HAL Domain (Level 0)", title=pcode,
            stroke="#6366f1",
            rows=[
                ("HAL", "name", pdom.get("name", "")),
                ("HAL", "scheme", "HAL Open Science"),
            ],
        )
        _draw_edge(parts, f"M {bx + 330} 1177 L {bx + 425} 1177", "subDomainOf", bx + 377.5, 1162, color="#818cf8", dashed=True, marker="subArr")

    parts.append("</svg>")
    return "\n".join(parts)


def render_all_projects_clean_svg(conn: kuzu.Connection) -> str:
    """Clean 3-column Portfolio SVG showing ToICar + PRETIV + TAURUS + Shared Bridge Researchers + ROR Orgs."""
    projects = sorted(
        _fetch_nodes(conn, "Project"),
        key=lambda p: (0 if p.get("reference") == "ANR-21-CE33-0012" else 1, str(p.get("acronym") or "")),
    )
    cfps = {c["reference"]: c for c in _fetch_nodes(conn, "CallForProject")}
    all_pubs: dict[str, tuple[str, dict[str, Any]]] = {}
    for ptbl in ("JournalArticle", "ConferencePaper", "BookChapter", "Publication"):
        for p in _fetch_nodes(conn, ptbl):
            all_pubs[p["id"]] = (ptbl, p)
    authors = {a["id"]: a for a in _fetch_nodes(conn, "Author")}
    affs = _fetch_nodes(conn, "Affiliation")
    all_orgs: dict[str, tuple[str, dict[str, Any]]] = {}
    for otbl in ("University", "Laboratory", "Company", "FundingAgency", "Organization"):
        for o in _fetch_nodes(conn, otbl):
            all_orgs[o["id"]] = (otbl, o)

    e_has_rp = _fetch_edges(conn, "HAS_RESEARCH_PRODUCT")
    e_authored = _fetch_edges(conn, "AUTHORED")
    e_resp = _fetch_edges(conn, "IS_RESPONSIBLE_FOR")

    pub_to_proj = {b: a for a, b, _ in e_has_rp}
    proj_to_pubs: dict[str, list[str]] = {}
    for a, b, _ in e_has_rp:
        if b in all_pubs:
            proj_to_pubs.setdefault(a, []).append(b)
    proj_leader = {b: authors[a]["full_name"] for a, b, _ in e_resp if a in authors}

    # Find shared researchers & project leaders for the middle Bridge Band
    aut_proj_stats: dict[str, dict[str, tuple[str, int]]] = {}
    for af in affs:
        aid = af.get("author_id")
        pid = af.get("publication_id")
        prid = pub_to_proj.get(pid)
        if not aid or not prid:
            continue
        cur_role, cur_set = aut_proj_stats.setdefault(aid, {}).get(prid, ("member", set()))  # type: ignore[assignment]
        if af.get("role") == "leader":
            cur_role = "leader"
        cur_set.add(pid)
        aut_proj_stats[aid][prid] = (cur_role, cur_set)  # type: ignore[assignment]

    # Pick top 5 key researchers: shared across >1 project first, then project leaders
    key_authors = sorted(
        [authors[aid] for aid in aut_proj_stats if aid in authors],
        key=lambda a: (
            0 if len(aut_proj_stats[a["id"]]) > 1 else 1,
            0 if any(r == "leader" for r, _ in aut_proj_stats[a["id"]].values()) else 1,
            -sum(len(s) for _, s in aut_proj_stats[a["id"]].values()),
            a["full_name"],
        ),
    )[:5]

    W, H = 1600, 1340
    parts = _svg_open(
        W,
        H,
        "EdgeWatch — Real Instances Portfolio (ToICar + PRETIV + TAURUS)",
        f"{len(projects)} Projects · {len(cfps)} Call for Projects · {len(all_pubs)} Research Products · {len(authors)} Persons · {len(all_orgs)} ROR Organizations",
    )

    # ---- BAND 1: 3 PROJECT COLUMNS (y = 88..710) ----
    _draw_section_band(parts, 24, 88, W - 48, 620, "1. Funded Projects: ANR -> Call for Project -> Project -> Research Products", "#e07a7a")

    col_w = 486
    gap = 26
    start_x = 44
    proj_centers: dict[str, float] = {}

    for idx, proj in enumerate(projects[:3]):
        px = start_x + idx * (col_w + gap)
        cx = px + col_w / 2
        proj_centers[proj["id"]] = cx
        ref = proj.get("reference", "")
        cfp = cfps.get(ref, {})
        p_pubs = sorted(proj_to_pubs.get(proj["id"], []), key=lambda pid: str(all_pubs[pid][1].get("publication_date") or ""), reverse=True)

        # Call for Project card
        _draw_card(
            parts, px, 130, col_w, 108, class_tag="Call for Project (ANR)", title=f"{ref} ({cfp.get('scheme', 'ANR')})",
            stroke="#c084fc",
            pill_right=(f"{cfp.get('amount', 0):,.0f} EUR", "#c084fc"),
            rows=[
                ("OALEX", "awardId", cfp.get("openalex_award_id", "—")),
                ("OALEX", "awardsOrg", "awardsOrganization -> ROR Lab/Univ"),
                ("ROR", "funder", "ANR (ror:00rbzpz17)  [awardsCall]"),
            ],
        )
        _draw_edge(parts, f"M {cx:.1f} 238 L {cx:.1f} 272", "fundsProject", cx, 255, color="#e07a7a", marker="arrRed")

        # Project card
        _draw_card(
            parts, px, 272, col_w, 114, class_tag="Project", title=f"{proj.get('acronym')} — {ref}",
            stroke="#e07a7a",
            pill_right=(f"{len(p_pubs)} pubs", "#e07a7a"),
            rows=[
                ("OAIRE", "title", proj.get("title", "")),
                ("OAIRE", "start", proj.get("start_date") or "—"),
                ("OALEX", "leader", proj_leader.get(proj["id"], "—")),
            ],
        )
        _draw_edge(parts, f"M {cx:.1f} 386 L {cx:.1f} 418", "hasResearchProduct", cx, 402, color="#fb7185")

        # Clean compact Research Products list card
        parts.append(f'<rect x="{px}" y="418" width="{col_w}" height="270" rx="9" fill="#111215" stroke="#fb7185" stroke-width="1.4" />')
        parts.append(f'<rect x="{px}" y="418" width="{col_w}" height="28" rx="9" fill="rgba(255,255,255,0.035)" />')
        parts.append(f'<text x="{px + 12}" y="436" fill="#fb7185" font-size="10" font-weight="700">RESEARCH PRODUCTS ({len(p_pubs)} FROM HAL OPEN SCIENCE)</text>')

        for j, pid in enumerate(p_pubs[:6]):
            ptbl, pub = all_pubs[pid]
            ry = 462 + j * 37
            tag = "ART" if ptbl == "JournalArticle" else "COMM"
            tcol = "#fb7185" if tag == "ART" else "#e5484d"
            parts.append(f'<rect x="{px + 10}" y="{ry - 11}" width="38" height="15" rx="4" fill="{tcol}" />')
            parts.append(f'<text x="{px + 29}" y="{ry - 0.5}" text-anchor="middle" fill="#111215" font-size="8.2" font-weight="800">{tag}</text>')
            parts.append(f'<text x="{px + 56}" y="{ry}" fill="#f1f5f9" font-size="10.2" font-weight="600">{escape(_short(pub.get("title", ""), 58))}</text>')
            meta = f"{pub.get('publication_date') or '—'}  ·  {pub.get('doi') or str(pub.get('uri') or '').replace('https://hal.science/', 'hal:')}"
            parts.append(f'<text x="{px + 56}" y="{ry + 14}" fill="#8a8f98" font-size="9">{escape(_short(meta, 62))}</text>')

    # ---- BAND 2: EXPLICIT PERSON - AFFILIATION -[:hasPerson]-> PERSON (y = 728..1096) ----
    _draw_section_band(parts, 24, 728, W - 48, 368, "2. Project -[:hasParticipant]-> & Publication -[:hasAuthor]-> Person - Affiliation -[:hasPerson]-> Person / -[:hasOrganization]-> Org", "#2dd4bf")

    rc_w = 290
    rc_gap = 18
    for i, aut in enumerate(key_authors):
        ax = 44 + i * (rc_w + rc_gap)
        cx = ax + rc_w / 2
        stats = aut_proj_stats.get(aut["id"], {})
        is_bridge = len(stats) > 1
        has_leader = any(r == "leader" for r, _ in stats.values())
        pill = ("BRIDGE", "#f59e0b") if is_bridge else ("LEADER", "#e07a7a") if has_leader else ("MEMBER", "#2dd4bf")
        aff_rows: list[tuple[str, str, str]] = []
        for prid, (role, pset) in sorted(stats.items()):
            acr = next((p["acronym"] for p in projects if p["id"] == prid), prid)
            aff_rows.append(("OALEX" if role == "leader" else "HAL", acr, f"role={role} ({len(pset)} pubs)"))
        if len(aff_rows) < 3:
            aff_rows.append(("HAL", "links", "<- hasParticipant / hasAuthor"))
        aff_rows.append(("ROR", "hasOrganization", "-> ROR Organization"))

        # Card A: Person - Affiliation
        _draw_card(
            parts, ax, 770, rc_w, 126, class_tag="Person - Affiliation", title=aut.get("full_name", ""),
            stroke="#2dd4bf",
            pill_right=pill,
            rows=aff_rows[:4],
        )
        # Explicit arrow: Person - Affiliation -[:hasPerson]-> Person
        _draw_edge(parts, f"M {cx:.1f} 896 L {cx:.1f} 940", "hasPerson", cx, 918, color="#14b8a6")

        # Card B: Person (Author)
        _draw_card(
            parts, ax, 940, rc_w, 130, class_tag="Person (Author)", title=aut.get("full_name", ""),
            stroke="#f59e0b" if is_bridge else ("#e07a7a" if has_leader else "#14b8a6"),
            rows=[
                ("ORCID" if aut.get("orcid_id") else "HAL", "orcidId", aut.get("orcid_id") or "—"),
                ("HAL", "idHal", aut.get("id_hal") or "—"),
                ("ROR", "hasMember", "<- ROR Organization"),
                ("HAL", "domain", "hasResearchDomain -> HAL"),
            ],
        )

    # ---- BAND 3: KEY ROR v2 ORGANIZATIONS + associatedWith (y = 1114..1314) ----
    _draw_section_band(parts, 24, 1114, W - 48, 200, "3. Authoritative ROR v2 Organizations (Laboratory -[:associatedWith]-> Organization)", "#f97316")

    priority_rors = [
        "org:ror:04y5kwa70",  # UTC
        "org:ror:0075hvk77",  # Heudiasyc
        "org:ror:00rbzpz17",  # ANR
        "org:ror:02feahw73",  # CNRS
    ]
    picked_orgs: list[tuple[str, dict[str, Any]]] = [all_orgs[oid] for oid in priority_rors if oid in all_orgs]
    for oid, pair in sorted(all_orgs.items(), key=lambda kv: (kv[1][0], kv[1][1].get("name", ""))):
        if oid not in priority_rors and len(picked_orgs) < 5:
            picked_orgs.append(pair)

    for i, (cls_name, o) in enumerate(picked_orgs[:5]):
        ox = 44 + i * (rc_w + rc_gap)
        ocol = {"University": "#f97316", "Laboratory": "#84cc16", "FundingAgency": "#f59e0b", "Company": "#ea580c"}.get(cls_name, "#fb923c")
        extra_rel = (
            ("ROR", "rel", "associatedWith -> UTC")
            if cls_name == "Laboratory"
            else ("OAIRE", "rel", "awardsCall -> CallForProject")
            if o.get("acronym") == "ANR"
            else ("OAIRE", "rel", "hasProject / hasMember")
        )
        _draw_card(
            parts, ox, 1156, rc_w, 138, class_tag=cls_name, title=o.get("acronym") or o.get("name", ""),
            stroke=ocol,
            rows=[
                ("ROR", "name", o.get("name", "")),
                ("ROR", "ror", str(o.get("ror") or "").replace("https://ror.org/", "ror:")),
                ("ROR", "loc", f"{o.get('city') or '—'} / {o.get('country') or '—'}"),
                extra_rel,
            ],
        )

    # Explicit arrow between Heudiasyc (col 1) and UTC (col 0) labeled associatedWith
    if len(picked_orgs) >= 2 and picked_orgs[1][0] == "Laboratory" and picked_orgs[0][0] == "University":
        _draw_edge(parts, "M 352 1225 L 334 1225", "associatedWith", 343, 1146, color="#84cc16")

    parts.append("</svg>")
    return "\n".join(parts)


def export_all_svgs(conn: kuzu.Connection, output_dir: Path = DEFAULT_EXPORTS_DIR) -> dict[str, Path]:
    """Generate clean, shareable English SVGs for Schema & Real Instances."""
    output_dir.mkdir(parents=True, exist_ok=True)

    schema_path = output_dir / "schema_en.svg"
    schema_path.write_text(render_official_schema_svg(), encoding="utf-8")

    toicar_path = output_dir / "real_instances_toicar_en.svg"
    toicar_path.write_text(render_toicar_clean_svg(conn), encoding="utf-8")

    all_inst_path = output_dir / "real_instances_all_projects_en.svg"
    all_inst_path.write_text(render_all_projects_clean_svg(conn), encoding="utf-8")

    return {
        "schema_en": schema_path,
        "real_instances_toicar_en": toicar_path,
        "real_instances_all_projects_en": all_inst_path,
    }


def main() -> None:
    db = kuzu.Database(str(DB_DIR))
    conn = kuzu.Connection(db)
    paths = export_all_svgs(conn)
    for k, p in paths.items():
        print(f"Exported {k}: {p}")


if __name__ == "__main__":
    main()
