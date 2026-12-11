"""End-to-end ToICar (ANR-21-CE33-0012) KuzuDB pipeline using isolated API adapters.

Usage:
    uv run python -m src.pipeline
    uv run python -m src.pipeline --refresh
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import kuzu
from rich.console import Console
from rich.table import Table

from src.adapters import HALAdapter, OpenAIREAdapter, OpenAlexAdapter, ORCIDAdapter, RORAdapter
from src.config import DB_DIR, ROOT_DIR, TARGET_PROJECTS
from src.graph.lite_exporter import export_lightweight_instances_html, export_toicar_only_lite_html
from src.graph.loader import load_bundle_into_kuzu
from src.graph.svg_exporter import DEFAULT_EXPORTS_DIR, export_all_svgs
from src.graph.queries import (
    query_sample_paper_full_trace,
    query_toicar_domains,
    query_toicar_funding,
    query_toicar_publications,
)
from src.graph.schema import initialize_schema
from src.graph.visualizer import export_graph_html
from src.models import GraphBundle

console = Console()
DEFAULT_VIZ_PATH = ROOT_DIR / "src" / "toicar_graph.html"


def build_toicar_database(
    db_path: Path = DB_DIR,
    force_refresh: bool = False,
    recreate_db: bool = True,
    viz_output: Path | None = None,
) -> tuple[kuzu.Database, kuzu.Connection, dict]:
    """Run independent API adapters (OpenAIRE, OpenAlex, HAL, ROR v2) across TARGET_PROJECTS and load KuzuDB."""
    console.rule("[bold cyan]1. Executando adaptadores (HAL Base + OpenAIRE + OpenAlex + ROR v2)")

    bundle = GraphBundle()
    openaire = OpenAIREAdapter()
    openalex = OpenAlexAdapter()
    hal = HALAdapter()

    total_oaire_pubs = 0
    total_oalex_pubs = 0
    total_hal_pubs = 0

    for proj in TARGET_PROJECTS:
        acronym = proj["acronym"]
        anr_code = proj["anr_code"]
        award_id = proj["openalex_award_id"]

        # Adapter 1: OpenAIRE (Authoritative Project & consortium backbone)
        oaire_raw = openaire.fetch(anr_code, force_refresh=force_refresh)
        oaire_bundle = openaire.to_graph_bundle(oaire_raw, anr_code=anr_code, default_acronym=acronym)
        bundle.merge(oaire_bundle)
        total_oaire_pubs += int(oaire_bundle.metrics.get("openaire_pubs", 0))

        # Adapter 2: OpenAlex (Authoritative CallForProject, amount, lead_investigator, AWARD)
        oalex_raw = openalex.fetch(award_id, force_refresh=force_refresh)
        oalex_bundle = openalex.to_graph_bundle(
            oalex_raw, anr_code=anr_code, award_id=award_id, default_acronym=acronym, include_works=False
        )
        bundle.merge(oalex_bundle)
        total_oalex_pubs += int(oalex_bundle.metrics.get("openalex_pubs", 0))
        leader_name = oalex_bundle.metrics.get("lead_investigator", "")

        # Adapter 3: HAL Open Science (Base model: Publications, Containers, Authors, Affiliations + role, HAL Domains)
        hal_raw = hal.fetch(anr_code, force_refresh=force_refresh)
        hal_bundle = hal.to_graph_bundle(
            hal_raw,
            anr_code=anr_code,
            leader_names={leader_name} if leader_name else set(),
        )
        bundle.merge(hal_bundle)
        total_hal_pubs += int(hal_bundle.metrics.get("hal_pubs", 0))

        console.print(
            f"[bold cyan]{acronym}[/bold cyan] ({anr_code} / {award_id}): "
            f"HAL=[bold green]{hal_bundle.metrics.get('hal_pubs', 0)}[/bold green] pubs, "
            f"leader=[bold yellow]{leader_name or 'N/A'}[/bold yellow]"
        )

    # Adapter 4: ORCID Public API v3.0 (Authoritative researcher ORCID identity & employments)
    orcid = ORCIDAdapter()
    orcid.enrich_bundle(bundle, force_refresh=force_refresh)
    console.print(
        f"[green]ORCIDAdapter[/green]: "
        f"{bundle.metrics.get('orcid_matched_authors', 0)}/{bundle.metrics.get('orcid_profiles', 0)} pesquisadores verificados no ORCID v3.0."
    )

    # Adapter 5: ROR v2 (Sole authoritative source for University, Laboratory, FundingAgency, Company)
    ror = RORAdapter()
    ror.enrich_bundle(bundle, force_refresh=force_refresh)
    console.print(
        f"[dark_orange]RORAdapter[/dark_orange]: "
        f"{bundle.metrics.get('ror_orgs', 0)} organizações normalizadas."
    )

    console.rule("[bold cyan]2. Inicializando e populando o KuzuDB")
    if recreate_db and db_path.exists():
        if db_path.is_dir():
            shutil.rmtree(db_path)
        else:
            db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    db = kuzu.Database(str(db_path))
    conn = kuzu.Connection(db)
    initialize_schema(conn)
    counts = load_bundle_into_kuzu(conn, bundle)

    if viz_output is not None:
        export_graph_html(conn, viz_output)
        export_all_svgs(conn, DEFAULT_EXPORTS_DIR)
        export_lightweight_instances_html(conn)
        export_toicar_only_lite_html(conn)
        console.print(f"[bold cyan]Visualizador Unificado (3D + Esquema + Instâncias) gerado em:[/bold cyan] {viz_output}")
        console.print(f"[bold cyan]SVGs e HTMLs leves em inglês gerados em:[/bold cyan] {DEFAULT_EXPORTS_DIR}")

    return db, conn, {
        "counts": counts,
        "openaire_pubs": total_oaire_pubs,
        "openalex_pubs": total_oalex_pubs,
        "hal_pubs": total_hal_pubs,
        "ror_orgs": bundle.metrics.get("ror_orgs", 0),
    }


def print_report(conn: kuzu.Connection, summary: dict) -> None:
    """Display rich verification tables for Luyen & Marie-Hélène's review."""
    console.rule("[bold cyan]3. Relatório do Grafo KuzuDB — Caso ToICar (UTC)")

    t_counts = Table(title="Resumo de Nós no KuzuDB")
    t_counts.add_column("Tabela de Nó", style="bold")
    t_counts.add_column("Total", justify="right", style="green")
    for tbl, cnt in summary["counts"].items():
        if cnt > 0:
            t_counts.add_row(tbl, str(cnt))
    console.print(t_counts)

    funding_rows = query_toicar_funding(conn)
    t_fund = Table(title="Financiamento (ANR -[:FUNDS]-> ToICar + Call for Project)")
    for col in ("funder", "project", "anr_code", "openalex_award_id", "start_date", "end_date", "link_source"):
        t_fund.add_column(col)
    for row in funding_rows:
        t_fund.add_row(
            *(
                str(row.get(c, ""))
                for c in ("funder", "project", "anr_code", "openalex_award_id", "start_date", "end_date", "link_source")
            )
        )
    console.print(t_fund)

    pub_rows = query_toicar_publications(conn)
    t_pubs = Table(title=f"Publicações do ToICar (OpenAIRE: {summary['openaire_pubs']} vs OpenAlex: {summary['openalex_pubs']})")
    t_pubs.add_column("Data", style="cyan")
    t_pubs.add_column("Tipo")
    t_pubs.add_column("Título")
    t_pubs.add_column("Veículo")
    t_pubs.add_column("Citações", justify="right")
    t_pubs.add_column("Fonte", style="magenta")
    for r in pub_rows:
        t_pubs.add_row(
            str(r["pub_date"]),
            str(r["pub_type"]),
            str(r["title"])[:70],
            str(r["venue"] or "—")[:35],
            str(r["citations"]),
            str(r["link_source"]),
        )
    console.print(t_pubs)

    trace_rows = query_sample_paper_full_trace(conn)
    if trace_rows:
        t_trace = Table(
            title=f"Exemplo Instanciado (1 Publicação): Author → Affiliation (Date) → Organization (ROR)\n[dim]{trace_rows[0]['publication']}[/dim]"
        )
        t_trace.add_column("#", justify="right")
        t_trace.add_column("Author (Person)", style="bold yellow")
        t_trace.add_column("Date", style="cyan")
        t_trace.add_column("Organization (ROR)", style="green")
        t_trace.add_column("ROR ID")
        for r in trace_rows:
            t_trace.add_row(
                str(r["rank"]),
                str(r["author"]),
                str(r["date"]),
                f"{r['organization']} ({r['country']})",
                str(r["org_ror"] or "—"),
            )
        console.print(t_trace)

    dom_rows = query_toicar_domains(conn)
    if dom_rows:
        t_dom = Table(title="Domínios Científicos (COVERS_DOMAIN + SUBDOMAIN_OF)")
        t_dom.add_column("Topic")
        t_dom.add_column("Subfield")
        t_dom.add_column("Field")
        t_dom.add_column("Pubs", justify="right")
        for r in dom_rows:
            t_dom.add_row(str(r["topic"]), str(r["subfield"] or "—"), str(r["field"] or "—"), str(r["pub_count"]))
        console.print(t_dom)


def build_utc_mass_database(
    db_path: Path = DB_DIR,
    *,
    max_docs: int | None = None,
    max_projects: int | None = None,
    force_refresh: bool = False,
    recreate_db: bool = True,
    viz_output: Path | None = None,
) -> tuple[kuzu.Database, kuzu.Connection, dict]:
    """Mass-ingestion UTC pipeline using cursorMark HAL pagination + OpenAIRE + OpenAlex + ORCID v3.0 + ROR v2."""
    console.rule(
        f"[bold cyan]1. Carga em Massa UTC (structId_i:93027, max_docs={max_docs or 'ALL'}, max_projects={max_projects or 'ALL'})"
    )

    bundle = GraphBundle()
    hal = HALAdapter()
    hal_raw = hal.fetch_utc_all(max_docs=max_docs, force_refresh=force_refresh)
    hal_bundle = hal.to_graph_bundle(hal_raw, anr_code=None)
    bundle.merge(hal_bundle)

    discovered = list(hal_bundle.metrics.get("discovered_projects") or [])
    target_refs = discovered if max_projects is None else discovered[:max_projects]
    console.print(
        f"[yellow]HALAdapter (UTC)[/yellow]: [bold green]{len(hal_raw.get('docs') or [])}[/bold green]/{hal_raw.get('numFound', 0)} docs, "
        f"[bold]{len(discovered)}[/bold] projetos ANR/EU descobertos (enriquecendo {len(target_refs)})."
    )

    # Enrich discovered ANR/EU projects via OpenAIRE (Project) + OpenAlex (CallForProject + lead_investigator)
    openaire = OpenAIREAdapter()
    openalex = OpenAlexAdapter()
    oalex_matched = 0
    project_leaders: dict[str, set[str]] = {}
    for pref in target_refs:
        try:
            oaire_raw = openaire.fetch(pref, force_refresh=force_refresh)
            bundle.merge(openaire.to_graph_bundle(oaire_raw, anr_code=pref, default_acronym=pref))
        except Exception:
            pass
        try:
            oalex_raw = openalex.fetch_by_funder_award_id(pref, force_refresh=force_refresh)
            if oalex_raw and oalex_raw.get("award"):
                oalex_matched += 1
                award_id = str(oalex_raw.get("awardId") or pref)
                oalex_bundle = openalex.to_graph_bundle(
                    oalex_raw,
                    anr_code=pref,
                    award_id=award_id,
                    default_acronym=pref,
                    include_works=False,
                )
                bundle.merge(oalex_bundle)
                leader_name = str(oalex_bundle.metrics.get("lead_investigator") or "").strip()
                if leader_name:
                    project_leaders.setdefault(f"project:{pref}", set()).add(leader_name.lower())
        except Exception:
            pass

    # Promote matched OpenAlex lead_investigators to role="leader" + IS_RESPONSIBLE_FOR in HAL affiliations
    if project_leaders:
        from src.models import EdgeRecord

        author_by_id = bundle.authors
        pub_to_projs: dict[str, set[str]] = {}
        for e in bundle.edges:
            if e.rel_type == "HAS_RESEARCH_PRODUCT":
                pub_to_projs.setdefault(e.to_id, set()).add(e.from_id)

        aff_to_author: dict[str, str] = {}
        aff_to_pub: dict[str, str] = {}
        for e in bundle.edges:
            if e.rel_type == "HOLDS_AFFILIATION":
                aff_to_author[e.to_id] = e.from_id
            elif e.rel_type == "RECORDED_FOR":
                aff_to_pub[e.from_id] = e.to_id

        for aff_id, aff in bundle.affiliations.items():
            aid = aff_to_author.get(aff_id)
            pid = aff_to_pub.get(aff_id)
            if not aid or not pid or aid not in author_by_id:
                continue
            aname = author_by_id[aid].full_name.strip().lower()
            for proj_id in pub_to_projs.get(pid, ()):
                leaders = project_leaders.get(proj_id)
                if leaders and any(aname == l or aname.split()[-1] == l.split()[-1] and aname.split()[0][:1] == l.split()[0][:1] for l in leaders):
                    aff.role = "leader"
                    bundle.edges.append(EdgeRecord("IS_RESPONSIBLE_FOR", aid, proj_id, source="OALEX"))

    console.print(
        f"[magenta]OpenAlexAdapter (UTC)[/magenta]: [bold]{oalex_matched}[/bold]/{len(target_refs)} projetos enriquecidos com CallForProject & PI."
    )

    # Verify researcher ORCIDs via ORCID Public API v3.0
    orcid = ORCIDAdapter()
    orcid.enrich_bundle(bundle, force_refresh=force_refresh)
    console.print(
        f"[green]ORCIDAdapter[/green]: "
        f"{bundle.metrics.get('orcid_matched_authors', 0)}/{bundle.metrics.get('orcid_profiles', 0)} pesquisadores verificados."
    )

    # Normalize all ROR organizations (uses local ror_dump.json if present, else ROR API v2 with retry)
    ror = RORAdapter()
    ror.enrich_bundle(bundle, force_refresh=force_refresh)
    console.print(f"[dark_orange]RORAdapter[/dark_orange]: {bundle.metrics.get('ror_orgs', 0)} organizações normalizadas.")

    console.rule("[bold cyan]2. Populando KuzuDB em lote (COPY FROM)")
    if recreate_db and db_path.exists():
        if db_path.is_dir():
            shutil.rmtree(db_path)
        else:
            db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    db = kuzu.Database(str(db_path))
    conn = kuzu.Connection(db)
    initialize_schema(conn)
    counts = load_bundle_into_kuzu(conn, bundle)

    if viz_output is not None:
        export_graph_html(conn, viz_output)
        console.print(f"[bold cyan]EdgeWatch (modo escala) gerado em:[/bold cyan] {viz_output}")

    return db, conn, {"counts": counts, "discovered_projects": len(discovered)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build, query, and visualize the EdgeWatch KuzuDB knowledge graph.")
    parser.add_argument("--refresh", action="store_true", help="Force re-fetching data from live APIs.")
    parser.add_argument(
        "--scope",
        choices=("projects", "utc"),
        default="projects",
        help="'projects' = 3 compact UTC projects (ToICar, PRETIV, TAURUS); 'utc' = mass UTC HAL ingestion.",
    )
    parser.add_argument(
        "--max-docs",
        type=int,
        default=None,
        help="Optional cap on HAL documents when running --scope utc (omit for ALL UTC docs).",
    )
    parser.add_argument(
        "--max-projects",
        type=int,
        default=None,
        help="Optional cap on discovered ANR/EU projects enriched via OpenAIRE & OpenAlex (omit for ALL).",
    )
    args = parser.parse_args()

    if args.scope == "utc":
        _db, conn, summary = build_utc_mass_database(
            max_docs=args.max_docs,
            max_projects=args.max_projects,
            force_refresh=args.refresh,
            viz_output=DEFAULT_VIZ_PATH,
        )
        t_counts = Table(title="Resumo de Nós no KuzuDB — Carga em Massa UTC")
        t_counts.add_column("Tabela de Nó", style="bold")
        t_counts.add_column("Total", justify="right", style="green")
        for tbl, cnt in summary["counts"].items():
            if cnt > 0:
                t_counts.add_row(tbl, str(cnt))
        console.print(t_counts)
    else:
        _db, conn, summary = build_toicar_database(force_refresh=args.refresh, viz_output=DEFAULT_VIZ_PATH)
        print_report(conn, summary)
    console.print(f"\n[bold green]Banco KuzuDB salvo em:[/bold green] {DB_DIR}")


if __name__ == "__main__":
    main()
