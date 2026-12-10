"""KuzuDB strongly-typed property graph schema — 1-to-1 with every class in Graph.png & src/models/.

Single-source rule: every node table has clean attributes coming from ONE authoritative API
(no duplicated multi-API fields on the same class).
"""

from __future__ import annotations

import kuzu

PUBLICATION_TABLES = ("Publication", "JournalArticle", "ConferencePaper", "BookChapter", "Patent")
ORGANIZATION_TABLES = ("Organization", "University", "Company", "FundingAgency", "Laboratory")
PERSON_TABLES = ("Person", "Author")

ALL_NODE_TABLES = (
    "Project",
    "CallForProject",
    "Publication",
    "JournalArticle",
    "ConferencePaper",
    "BookChapter",
    "Journal",
    "Conference",
    "Book",
    "Patent",
    "Organization",
    "University",
    "Company",
    "FundingAgency",
    "Laboratory",
    "Person",
    "Author",
    "Affiliation",
    "Domain",
)

_PUB_COLUMNS = """
    id STRING,
    title STRING,
    abstract STRING,
    keywords STRING,
    language STRING,
    publication_date STRING,
    publication_year INT64,
    doi STRING,
    uri STRING,
    citation_count INT64,
    source STRING,
    PRIMARY KEY (id)
"""

_ORG_COLUMNS = """
    id STRING,
    name STRING,
    acronym STRING,
    country STRING,
    city STRING,
    status STRING,
    ror STRING,
    isni STRING,
    wikidata STRING,
    source STRING,
    PRIMARY KEY (id)
"""

_PERSON_COLUMNS = """
    id STRING,
    first_name STRING,
    last_name STRING,
    full_name STRING,
    id_hal STRING,
    orcid_id STRING,
    primary_affiliation STRING,
    is_utc_primary BOOL,
    source STRING,
    PRIMARY KEY (id)
"""

NODE_TABLES_DDL: list[str] = [
    # Publication Layer (4 classes + 3 container classes + Patent)
    f"CREATE NODE TABLE IF NOT EXISTS Publication ({_PUB_COLUMNS})",
    f"CREATE NODE TABLE IF NOT EXISTS JournalArticle ({_PUB_COLUMNS})",
    f"CREATE NODE TABLE IF NOT EXISTS ConferencePaper ({_PUB_COLUMNS})",
    f"CREATE NODE TABLE IF NOT EXISTS BookChapter ({_PUB_COLUMNS})",
    """
    CREATE NODE TABLE IF NOT EXISTS Journal (
        id STRING, title STRING, abbreviated_title STRING,
        issn STRING, eissn STRING, publisher STRING, url STRING, source STRING,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Conference (
        id STRING, title STRING, start_date STRING, end_date STRING,
        city STRING, country STRING, source STRING,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Book (
        id STRING, title STRING, isbn STRING, publisher STRING,
        provisional BOOL, source STRING,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Patent (
        id STRING,
        title STRING,
        abstract STRING,
        keywords STRING,
        language STRING,
        publication_date STRING,
        publication_year INT64,
        doi STRING,
        uri STRING,
        citation_count INT64,
        patent_id STRING,
        application_date STRING,
        cpc_class STRING,
        source STRING,
        PRIMARY KEY (id)
    )
    """,
    # Project & Call for Project Layer
    """
    CREATE NODE TABLE IF NOT EXISTS Project (
        id STRING, reference STRING, acronym STRING, title STRING,
        funding_source STRING, summary STRING, start_date STRING,
        end_date STRING, source STRING,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS CallForProject (
        id STRING, reference STRING, openalex_award_id STRING, scheme STRING,
        amount DOUBLE, currency STRING, start_date STRING, end_date STRING, source STRING,
        PRIMARY KEY (id)
    )
    """,
    # Organization & Laboratory Layer (sole authoritative source: ROR v2)
    f"CREATE NODE TABLE IF NOT EXISTS Organization ({_ORG_COLUMNS})",
    f"CREATE NODE TABLE IF NOT EXISTS University ({_ORG_COLUMNS})",
    """
    CREATE NODE TABLE IF NOT EXISTS Company (
        id STRING, name STRING, acronym STRING, country STRING, city STRING,
        status STRING, ror STRING, isni STRING, wikidata STRING, siren STRING, source STRING,
        PRIMARY KEY (id)
    )
    """,
    f"CREATE NODE TABLE IF NOT EXISTS FundingAgency ({_ORG_COLUMNS})",
    """
    CREATE NODE TABLE IF NOT EXISTS Laboratory (
        id STRING, name STRING, acronym STRING, country STRING, city STRING,
        status STRING, ror STRING, isni STRING, wikidata STRING, rnsr STRING, source STRING,
        PRIMARY KEY (id)
    )
    """,
    # Person, Author & Affiliation (AuthorOrganization) Layer
    f"CREATE NODE TABLE IF NOT EXISTS Person ({_PERSON_COLUMNS})",
    f"CREATE NODE TABLE IF NOT EXISTS Author ({_PERSON_COLUMNS})",
    """
    CREATE NODE TABLE IF NOT EXISTS Affiliation (
        id STRING, publication_id STRING, author_id STRING, organization_id STRING,
        affiliation_date STRING, role STRING, author_rank INT64, is_corresponding BOOL, source STRING,
        PRIMARY KEY (id)
    )
    """,
    # Domain Layer (ResearchDomain)
    """
    CREATE NODE TABLE IF NOT EXISTS Domain (
        id STRING, name STRING, level STRING, scheme STRING, source STRING,
        PRIMARY KEY (id)
    )
    """,
]


def _pairs(from_tables: tuple[str, ...], to_tables: tuple[str, ...]) -> str:
    return ", ".join(f"FROM {f} TO {t}" for f in from_tables for t in to_tables)


REL_TABLES_DDL: list[str] = [
    "CREATE REL TABLE IF NOT EXISTS PUBLISHED_IN (FROM JournalArticle TO Journal, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS PRESENTED_AT (FROM ConferencePaper TO Conference, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS PART_OF (FROM BookChapter TO Book, FROM Laboratory TO University, FROM Laboratory TO Company, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS AUTHORED ({_pairs(('Author',), PUBLICATION_TABLES)}, author_rank INT64, is_corresponding BOOL, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS HOLDS_AFFILIATION ({_pairs(PERSON_TABLES, ('Affiliation',))}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS AFFILIATED_AT ({_pairs(('Affiliation',), ORGANIZATION_TABLES)}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS RECORDED_FOR ({_pairs(('Affiliation',), PUBLICATION_TABLES)}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS HAS_RESEARCH_PRODUCT ({_pairs(('Project',), PUBLICATION_TABLES)}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS FUNDED_BY ({_pairs(PUBLICATION_TABLES, ('CallForProject',))}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS FUNDS ({_pairs(('FundingAgency', 'Organization'), ('Project',))}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS AWARDS ({_pairs(('FundingAgency', 'Organization'), ('CallForProject',))}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS AWARD ({_pairs(('CallForProject',), ORGANIZATION_TABLES)}, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS SUPPORTS (FROM CallForProject TO Project, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS PARTICIPATES_IN_PROJECT ({_pairs(ORGANIZATION_TABLES, ('Project',))}, role STRING, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS HAS_PARTICIPANT (FROM Project TO Affiliation, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS PARTICIPATED_AT ({_pairs(PERSON_TABLES, ('Project',))}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS IS_RESPONSIBLE_FOR ({_pairs(PERSON_TABLES, ('Project',))}, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS COVERS_DOMAIN ({_pairs(PUBLICATION_TABLES, ('Domain',))}, score DOUBLE, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS TARGETS_DOMAIN (FROM Project TO Domain, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS SUBDOMAIN_OF (FROM Domain TO Domain, source STRING)",
    f"CREATE REL TABLE IF NOT EXISTS APPLICANT_OF ({_pairs(ORGANIZATION_TABLES, ('Patent',))}, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS INVENTED (FROM Author TO Patent, source STRING)",
    "CREATE REL TABLE IF NOT EXISTS CLASSIFIED_IN (FROM Patent TO Domain, source STRING)",
]


def initialize_schema(conn: kuzu.Connection) -> None:
    """Create all 18 node tables and polymorphic relationship tables in KuzuDB."""
    for ddl in NODE_TABLES_DDL:
        conn.execute(ddl)
    for ddl in REL_TABLES_DDL:
        conn.execute(ddl)
