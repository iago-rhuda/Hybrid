"""Verification & demonstration Cypher queries for the ToICar / UTC case study."""

from __future__ import annotations

from typing import Any

import kuzu


def _fetchall(conn: kuzu.Connection, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    res = conn.execute(query, params or {})
    cols = res.get_column_names()
    rows: list[dict[str, Any]] = []
    while res.has_next():
        vals = res.get_next()
        rows.append(dict(zip(cols, vals)))
    return rows


def query_toicar_funding(conn: kuzu.Connection) -> list[dict[str, Any]]:
    """Show FundingAgency (ANR) -[:FUNDS]-> Project (ToICar) and detailed CallForProject."""
    return _fetchall(
        conn,
        """
        MATCH (f:FundingAgency)-[rf:FUNDS]->(p:Project {reference: 'ANR-21-CE33-0012'})
        OPTIONAL MATCH (f)-[:AWARDS]->(g:CallForProject)-[:SUPPORTS]->(p)
        RETURN f.name AS funder,
               f.ror AS funder_ror,
               p.acronym AS project,
               p.reference AS anr_code,
               g.openalex_award_id AS openalex_award_id,
               g.amount AS amount,
               g.currency AS currency,
               g.start_date AS start_date,
               g.end_date AS end_date,
               rf.source AS link_source
        """,
    )


def query_toicar_publications(conn: kuzu.Connection) -> list[dict[str, Any]]:
    """Return all publications (JournalArticle, ConferencePaper, BookChapter) linked to ToICar."""
    return _fetchall(
        conn,
        """
        MATCH (p:Project {reference: 'ANR-21-CE33-0012'})-[r:HAS_RESEARCH_PRODUCT]->(pub)
        OPTIONAL MATCH (pub)-[:PUBLISHED_IN]->(j:Journal)
        OPTIONAL MATCH (pub)-[:PRESENTED_AT]->(c:Conference)
        OPTIONAL MATCH (pub)-[:PART_OF]->(b:Book)
        RETURN pub.title AS title,
               pub.publication_date AS pub_date,
               label(pub) AS pub_type,
               pub.doi AS doi,
               pub.citation_count AS citations,
               COALESCE(j.title, c.title, b.title, '—') AS venue,
               r.source AS link_source
        ORDER BY pub.publication_date DESC
        """,
    )


def query_sample_paper_full_trace(conn: kuzu.Connection, limit_authors: int = 10) -> list[dict[str, Any]]:
    """Luyen + Marie-Hélène example: 1 ToICar publication with Author -> Affiliation (Date) -> UniversityLab/Org."""
    top_pub = _fetchall(
        conn,
        """
        MATCH (p:Project {reference: 'ANR-21-CE33-0012'})-[:HAS_RESEARCH_PRODUCT]->(pub)
        RETURN pub.id AS pub_id, pub.title AS title
        ORDER BY pub.citation_count DESC, pub.publication_date DESC
        LIMIT 1
        """,
    )
    if not top_pub:
        return []

    pub_id = top_pub[0]["pub_id"]
    return _fetchall(
        conn,
        """
        MATCH (author:Author)-[:AUTHORED]->(pub)<-[:HAS_RESEARCH_PRODUCT]-(proj:Project)
        WHERE pub.id = $pub_id
        MATCH (author)-[:HOLDS_AFFILIATION]->(aff:Affiliation)-[:RECORDED_FOR]->(pub)
        MATCH (aff)-[:AFFILIATED_AT]->(org)
        RETURN proj.acronym AS project,
               pub.title AS publication,
               author.full_name AS author,
               aff.author_rank AS rank,
               aff.affiliation_date AS date,
               org.name AS organization,
               label(org) AS org_class,
               org.ror AS org_ror,
               org.country AS country
        ORDER BY aff.author_rank ASC
        LIMIT $lim
        """,
        {"pub_id": pub_id, "lim": limit_authors},
    )


def query_toicar_domains(conn: kuzu.Connection) -> list[dict[str, Any]]:
    """Show scientific domains covered by ToICar publications and their parent domain hierarchy."""
    return _fetchall(
        conn,
        """
        MATCH (:Project {reference: 'ANR-21-CE33-0012'})-[:HAS_RESEARCH_PRODUCT]->(pub)
        MATCH (pub)-[:COVERS_DOMAIN]->(topic:Domain)
        OPTIONAL MATCH (topic)-[:SUBDOMAIN_OF]->(subfield:Domain)-[:SUBDOMAIN_OF]->(field:Domain)
        RETURN topic.name AS topic,
               subfield.name AS subfield,
               field.name AS field,
               count(pub) AS pub_count
        ORDER BY pub_count DESC
        LIMIT 10
        """,
    )
