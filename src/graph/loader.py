"""API-agnostic KuzuDB loader: ingests canonical src/models/ DTOs into exact diagram node tables."""

from __future__ import annotations

import csv
import tempfile
from pathlib import Path
from typing import Any

import kuzu

from src.graph.schema import ALL_NODE_TABLES
from src.models import EdgeRecord, GraphBundle


def _clean_cell(val: Any) -> Any:
    if isinstance(val, str):
        return val.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return val


def _table_columns(conn: kuzu.Connection, table: str) -> list[str]:
    res = conn.execute(f"CALL TABLE_INFO('{table}') RETURN name")
    cols: list[str] = []
    while res.has_next():
        cols.append(str(res.get_next()[0]))
    return cols


def _copy_nodes(conn: kuzu.Connection, table: str, rows: list[dict[str, Any]], tmp_dir: Path) -> None:
    if not rows:
        return
    cols = _table_columns(conn, table)
    csv_path = tmp_dir / f"node_{table}.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(cols)
        for r in rows:
            writer.writerow([_clean_cell(r.get(c, "")) for c in cols])
    conn.execute(f"COPY {table} FROM '{csv_path.as_posix()}' (HEADER=true, ESCAPE='\"')")


def _copy_edges(
    conn: kuzu.Connection,
    rel_type: str,
    from_tbl: str,
    to_tbl: str,
    rows: list[tuple[str, str, dict[str, Any]]],
    tmp_dir: Path,
) -> None:
    if not rows:
        return
    prop_keys = _table_columns(conn, rel_type)
    csv_path = tmp_dir / f"edge_{rel_type}_{from_tbl}_{to_tbl}.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["from_id", "to_id", *prop_keys])
        for f_id, t_id, props in rows:
            writer.writerow([f_id, t_id, *[_clean_cell(props.get(k, "")) for k in prop_keys]])
    conn.execute(
        f"COPY {rel_type} FROM '{csv_path.as_posix()}' (FROM='{from_tbl}', TO='{to_tbl}', HEADER=true, ESCAPE='\"')"
    )


def load_bundle_into_kuzu(conn: kuzu.Connection, bundle: GraphBundle) -> dict[str, int]:
    """Bulk-load all single-source DTOs and typed edges into KuzuDB via CSV COPY FROM."""
    table_lookup: dict[str, str] = {}
    nodes_by_table: dict[str, list[dict[str, Any]]] = {}

    def _add(tbl: str, rec_id: str, data: dict[str, Any]) -> None:
        table_lookup[rec_id] = tbl
        nodes_by_table.setdefault(tbl, []).append(data)

    for p in bundle.projects.values():
        _add("Project", p.id, p.to_kuzu_dict())
    for cfp in bundle.call_for_projects.values():
        _add("CallForProject", cfp.id, cfp.to_kuzu_dict())
    for pub in bundle.publications.values():
        _add(pub.node_table, pub.id, pub.to_kuzu_dict())
    for j in bundle.journals.values():
        _add("Journal", j.id, j.to_kuzu_dict())
    for cf in bundle.conferences.values():
        _add("Conference", cf.id, cf.to_kuzu_dict())
    for b in bundle.books.values():
        _add("Book", b.id, b.to_kuzu_dict())
    for o in bundle.organizations.values():
        _add(o.node_table, o.id, o.to_kuzu_dict())
    for person in bundle.persons.values():
        _add(person.node_table, person.id, person.to_kuzu_dict())
    for aff in bundle.affiliations.values():
        _add("Affiliation", aff.id, aff.to_kuzu_dict())
    for d in bundle.domains.values():
        _add("Domain", d.id, d.to_kuzu_dict())
    for pat in bundle.patents.values():
        _add("Patent", pat.id, pat.to_kuzu_dict())

    edges_by_group: dict[tuple[str, str, str], list[tuple[str, str, dict[str, Any]]]] = {}
    seen_edges: set[tuple[str, str, str]] = set()
    for edge in bundle.edges:
        if edge.from_id not in table_lookup or edge.to_id not in table_lookup:
            continue
        sig = (edge.rel_type, edge.from_id, edge.to_id)
        if sig in seen_edges:
            continue
        seen_edges.add(sig)
        from_tbl = table_lookup[edge.from_id]
        to_tbl = table_lookup[edge.to_id]
        edges_by_group.setdefault((edge.rel_type, from_tbl, to_tbl), []).append(
            (edge.from_id, edge.to_id, edge.props)
        )

    with tempfile.TemporaryDirectory(prefix="kuzu_bulk_") as tmp_str:
        tmp_dir = Path(tmp_str)
        for tbl, rows in nodes_by_table.items():
            _copy_nodes(conn, tbl, rows, tmp_dir)
        for (rel_type, from_tbl, to_tbl), rows in edges_by_group.items():
            _copy_edges(conn, rel_type, from_tbl, to_tbl, rows, tmp_dir)

    return collect_node_counts(conn)


def collect_node_counts(conn: kuzu.Connection) -> dict[str, int]:
    counts: dict[str, int] = {}
    for tbl in ALL_NODE_TABLES:
        res = conn.execute(f"MATCH (n:{tbl}) RETURN count(n)")
        counts[tbl] = int(res.get_next()[0])
    return counts
