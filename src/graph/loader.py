"""API-agnostic KuzuDB loader: ingests canonical src/models/ DTOs into exact diagram node tables."""

from __future__ import annotations

import kuzu

from src.graph.schema import ALL_NODE_TABLES
from src.models import EdgeRecord, GraphBundle


def _merge_node(conn: kuzu.Connection, table: str, props: dict) -> None:
    set_fields = [f"n.{k} = ${k}" for k in props if k != "id"]
    query = f"MERGE (n:{table} {{id: $id}}) SET {', '.join(set_fields)}"
    conn.execute(query, props)


def load_bundle_into_kuzu(conn: kuzu.Connection, bundle: GraphBundle) -> dict[str, int]:
    """Persist all single-source DTOs into their exact diagram tables and upsert typed edges."""
    table_lookup: dict[str, str] = {}

    for p in bundle.projects.values():
        table_lookup[p.id] = "Project"
        _merge_node(conn, "Project", p.to_kuzu_dict())

    for g in bundle.grants.values():
        table_lookup[g.id] = "Grant"
        _merge_node(conn, "Grant", g.to_kuzu_dict())

    for pub in bundle.publications.values():
        tbl = pub.node_table
        table_lookup[pub.id] = tbl
        _merge_node(conn, tbl, pub.to_kuzu_dict())

    for j in bundle.journals.values():
        table_lookup[j.id] = "Journal"
        _merge_node(conn, "Journal", j.to_kuzu_dict())

    for cf in bundle.conferences.values():
        table_lookup[cf.id] = "Conference"
        _merge_node(conn, "Conference", cf.to_kuzu_dict())

    for b in bundle.books.values():
        table_lookup[b.id] = "Book"
        _merge_node(conn, "Book", b.to_kuzu_dict())

    for o in bundle.organizations.values():
        tbl = o.node_table
        table_lookup[o.id] = tbl
        _merge_node(conn, tbl, o.to_kuzu_dict())

    for person in bundle.persons.values():
        tbl = person.node_table
        table_lookup[person.id] = tbl
        _merge_node(conn, tbl, person.to_kuzu_dict())

    for aff in bundle.affiliations.values():
        table_lookup[aff.id] = "Affiliation"
        _merge_node(conn, "Affiliation", aff.to_kuzu_dict())

    for d in bundle.domains.values():
        table_lookup[d.id] = "Domain"
        _merge_node(conn, "Domain", d.to_kuzu_dict())

    for pat in bundle.patents.values():
        table_lookup[pat.id] = "Patent"
        _merge_node(conn, "Patent", pat.to_kuzu_dict())

    for edge in bundle.edges:
        _upsert_edge(conn, edge, table_lookup)

    return collect_node_counts(conn)


def _upsert_edge(conn: kuzu.Connection, edge: EdgeRecord, table_lookup: dict[str, str]) -> None:
    if edge.from_id not in table_lookup or edge.to_id not in table_lookup:
        return
    from_tbl = table_lookup[edge.from_id]
    to_tbl = table_lookup[edge.to_id]
    set_clauses = [f"r.{k} = $p_{k}" for k in edge.props]
    set_sql = f" SET {', '.join(set_clauses)}" if set_clauses else ""
    params = {"from_id": edge.from_id, "to_id": edge.to_id}
    for k, v in edge.props.items():
        params[f"p_{k}"] = v

    query = (
        f"MATCH (a:{from_tbl} {{id: $from_id}}), (b:{to_tbl} {{id: $to_id}}) "
        f"MERGE (a)-[r:{edge.rel_type}]->(b){set_sql}"
    )
    conn.execute(query, params)


def collect_node_counts(conn: kuzu.Connection) -> dict[str, int]:
    counts: dict[str, int] = {}
    for tbl in ALL_NODE_TABLES:
        res = conn.execute(f"MATCH (n:{tbl}) RETURN count(n)")
        counts[tbl] = int(res.get_next()[0])
    return counts
