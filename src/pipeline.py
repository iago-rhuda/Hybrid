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

from src.adapters import OpenAIREAdapter, OpenAlexAdapter, RORAdapter
from src.config import DB_DIR, ROOT_DIR, TOICAR_ANR_CODE, TOICAR_OPENALEX_AWARD_ID
from src.graph.loader import load_bundle_into_kuzu
from src.graph.queries import (
    query_sample_paper_full_trace,
    query_toicar_domains,
    query_toicar_funding,
    query_toicar_publications,
)
from src.graph.schema import initialize_schema
from src.graph.schema_exporter import DEFAULT_SCHEMA_HTML_PATH, export_schema_explorer_html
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
    """Run independent API adapters (OpenAIRE, OpenAlex, ROR v2), merge GraphBundles, and load KuzuDB."""
    console.rule("[bold cyan]1. Executando adaptadores independentes (OpenAIRE, OpenAlex, ROR v2)")

    bundle = GraphBundle()

    # Adapter 1: OpenAIRE (Primary project & funding backbone)
    openaire = OpenAIREAdapter()
    oaire_raw = openaire.fetch(TOICAR_ANR_CODE, force_refresh=force_refresh)
    bundle.merge(openaire.to_graph_bundle(oaire_raw, anr_code=TOICAR_ANR_CODE))
    console.print(
        f"[blue]OpenAIREAdapter[/blue] ({TOICAR_ANR_CODE}): "
        f"projeto={'OK' if bundle.metrics.get('openaire_project_found') else 'N/A'}, "
        f"publicações=[bold]{bundle.metrics.get('openaire_pubs', 0)}[/bold]"
    )

    # Adapter 2: OpenAlex (Enrichment for project-publication links, authors, affiliations, venues, domains)
    openalex = OpenAlexAdapter()
    oalex_raw = openalex.fetch(TOICAR_OPENALEX_AWARD_ID, force_refresh=force_refresh)
    bundle.merge(openalex.to_graph_bundle(oalex_raw, anr_code=TOICAR_ANR_CODE, award_id=TOICAR_OPENALEX_AWARD_ID))
    console.print(
        f"[magenta]OpenAlexAdapter[/magenta] (awards.id:{TOICAR_OPENALEX_AWARD_ID}): "
        f"publicações associadas=[bold green]{bundle.metrics.get('openalex_pubs', 0)}[/bold green]"
    )

    # Adapter 3: ROR v2 (Canonical organization normalization)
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
        export_schema_explorer_html(DEFAULT_SCHEMA_HTML_PATH)
        console.print(f"[bold cyan]Visualizador 3D gerado em:[/bold cyan] {viz_output}")
        console.print(f"[bold cyan]Schema Explorer sincronizado em:[/bold cyan] {DEFAULT_SCHEMA_HTML_PATH}")

    return db, conn, {
        "counts": counts,
        "openaire_pubs": bundle.metrics.get("openaire_pubs", 0),
        "openalex_pubs": bundle.metrics.get("openalex_pubs", 0),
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
    t_fund = Table(title="Financiamento (ANR -[:FUNDS]-> ToICar + Grant)")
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Build, query, and visualize the ToICar KuzuDB knowledge graph.")
    parser.add_argument("--refresh", action="store_true", help="Force re-fetching data from live APIs.")
    args = parser.parse_args()

    _db, conn, summary = build_toicar_database(force_refresh=args.refresh, viz_output=DEFAULT_VIZ_PATH)
    print_report(conn, summary)
    console.print(f"\n[bold green]Banco KuzuDB salvo em:[/bold green] {DB_DIR}")


if __name__ == "__main__":
    main()
