"""Data builder for the unified Schema & Real Project Instances tabs inside toicar_graph.html.

- Full Schema: HAL-first + HAL Domain Hierarchy + Call for Project + Person-Affiliation.role
- Real Instances per Project (ToICar, PRETIV, TAURUS): dynamically queried from KuzuDB.
"""

from __future__ import annotations

from typing import Any

import kuzu

TABLE_STYLE: dict[str, str] = {
    "Journal": "#cbd5e1",
    "Conference": "#a1a1aa",
    "Book": "#71717a",
    "JournalArticle": "#fb7185",
    "ConferencePaper": "#e5484d",
    "BookChapter": "#fda4af",
    "Publication": "#f87171",
    "Project": "#e07a7a",
    "CallForProject": "#c084fc",
    "Domain": "#818cf8",
    "Affiliation": "#2dd4bf",
    "Author": "#14b8a6",
    "University": "#f97316",
    "Laboratory": "#84cc16",
    "FundingAgency": "#f59e0b",
    "Company": "#ea580c",
    "Organization": "#fb923c",
    "Patent": "#4ade80",
}

OFFICIAL_SCHEMA: dict[str, Any] = {
    "nodes": [
        {
            "id": "ResearchProduct", "label": "Research Product", "x": 360, "y": 64, "w": 240, "h": 120, "stroke": "#94a3b8",
            "desc": "Superclasse abstrata de produção científica (HAL como modelo de base).",
            "attrs": [
                {"k": "id (halId / uri)", "v": "STRING (PK)", "src": "HAL", "api": "halId_s / uri_s"},
                {"k": "title", "v": "STRING", "src": "HAL", "api": "title_s[0]"},
                {"k": "producedDate", "v": "DATE", "src": "HAL", "api": "producedDate_s"},
                {"k": "language", "v": "STRING", "src": "HAL", "api": "language_s[0]"},
            ],
        },
        {
            "id": "Data", "label": "Data", "x": 40, "y": 236, "w": 220, "h": 102, "stroke": "#38bdf8",
            "desc": "Conjuntos de dados científicos (docType_s = DATA no HAL).",
            "attrs": [
                {"k": "doi", "v": "STRING", "src": "HAL", "api": "doiId_s"},
                {"k": "repository", "v": "STRING", "src": "OAIRE", "api": "collectedFrom"},
                {"k": "license", "v": "STRING", "src": "HAL", "api": "licence_s"},
            ],
        },
        {
            "id": "Software", "label": "Software", "x": 370, "y": 236, "w": 220, "h": 102, "stroke": "#38bdf8",
            "desc": "Código-fonte e software científico (docType_s = SOFTWARE no HAL + SWHID).",
            "attrs": [
                {"k": "swhid", "v": "STRING", "src": "HAL", "api": "swhidId_s"},
                {"k": "repositoryUrl", "v": "STRING", "src": "HAL", "api": "softCodeRepository_s"},
                {"k": "programmingLang", "v": "STRING[]", "src": "HAL", "api": "softProgrammingLanguage_s"},
            ],
        },
        {
            "id": "Publication", "label": "Publication", "x": 690, "y": 236, "w": 240, "h": 156, "stroke": "#f87171",
            "desc": "Classe-base de publicações científicas (base: HAL Open Science).",
            "attrs": [
                {"k": "halId / uri", "v": "STRING", "src": "HAL", "api": "halId_s / uri_s"},
                {"k": "doi", "v": "STRING", "src": "HAL", "api": "doiId_s"},
                {"k": "abstract", "v": "STRING", "src": "HAL", "api": "abstract_s[0]"},
                {"k": "keywords", "v": "STRING[]", "src": "HAL", "api": "keyword_s"},
                {"k": "publicationDate", "v": "DATE", "src": "HAL", "api": "publicationDate_s"},
                {"k": "docType", "v": "ENUM", "src": "HAL", "api": "docType_s (ART/COMM/COUV/PATENT)"},
            ],
        },
        {
            "id": "Patent", "label": "Patent", "x": 370, "y": 376, "w": 220, "h": 120, "stroke": "#4ade80",
            "desc": "Subclasse de Publication — Patentes (HAL docType_s=PATENT + scanR).",
            "attrs": [
                {"k": "patentNumber", "v": "STRING", "src": "HAL", "api": "number_s (docType=PATENT)"},
                {"k": "applicationDate", "v": "DATE", "src": "SCANR", "api": "patents.applicationDate"},
                {"k": "cpcClass", "v": "STRING", "src": "SCANR", "api": "patents.cpc.code"},
                {"k": "country", "v": "STRING", "src": "HAL", "api": "country_s"},
            ],
        },
        {
            "id": "Journal", "label": "Journal", "x": 40, "y": 524, "w": 220, "h": 102, "stroke": "#cbd5e1",
            "desc": "Periódico científico (container de JournalArticle).",
            "attrs": [
                {"k": "title", "v": "STRING", "src": "HAL", "api": "journalTitle_s"},
                {"k": "issn / eissn", "v": "STRING", "src": "HAL", "api": "journalIssn_s / journalEissn_s"},
                {"k": "publisher", "v": "STRING", "src": "HAL", "api": "journalPublisher_s"},
            ],
        },
        {
            "id": "JournalArticle", "label": "Journal Article", "x": 370, "y": 524, "w": 220, "h": 102, "stroke": "#fb7185",
            "desc": "Subclasse de Publication (HAL docType_s = ART), ligada a Journal via publishedIn.",
            "attrs": [
                {"k": "volume", "v": "STRING", "src": "HAL", "api": "volume_s"},
                {"k": "issue", "v": "STRING", "src": "HAL", "api": "issue_s"},
                {"k": "pages", "v": "STRING", "src": "HAL", "api": "page_s"},
            ],
        },
        {
            "id": "Conference", "label": "Conference", "x": 40, "y": 654, "w": 220, "h": 102, "stroke": "#a1a1aa",
            "desc": "Evento científico (container de ConferencePaper).",
            "attrs": [
                {"k": "title", "v": "STRING", "src": "HAL", "api": "conferenceTitle_s"},
                {"k": "startDate / endDate", "v": "DATE", "src": "HAL", "api": "conferenceStartDate_s / EndDate_s"},
                {"k": "city / country", "v": "STRING", "src": "HAL", "api": "city_s / country_s"},
            ],
        },
        {
            "id": "ConferencePaper", "label": "Conference Paper", "x": 370, "y": 654, "w": 220, "h": 102, "stroke": "#e5484d",
            "desc": "Subclasse de Publication (HAL docType_s = COMM), ligada a Conference via presentedAt.",
            "attrs": [
                {"k": "proceedingsTitle", "v": "STRING", "src": "HAL", "api": "bookTitle_s"},
                {"k": "pages", "v": "STRING", "src": "HAL", "api": "page_s"},
                {"k": "invited", "v": "BOOL", "src": "HAL", "api": "invitedCommunication_s"},
            ],
        },
        {
            "id": "Book", "label": "Book", "x": 40, "y": 784, "w": 220, "h": 102, "stroke": "#71717a",
            "desc": "Livro ou coletânea (container de BookChapter).",
            "attrs": [
                {"k": "title", "v": "STRING", "src": "HAL", "api": "bookTitle_s"},
                {"k": "isbn", "v": "STRING", "src": "HAL", "api": "isbn_s"},
                {"k": "publisher", "v": "STRING[]", "src": "HAL", "api": "publisher_s"},
            ],
        },
        {
            "id": "BookChapter", "label": "Book Chapter", "x": 370, "y": 784, "w": 220, "h": 102, "stroke": "#fda4af",
            "desc": "Subclasse de Publication (HAL docType_s = COUV), ligada a Book via partOf.",
            "attrs": [
                {"k": "pages", "v": "STRING", "src": "HAL", "api": "page_s"},
                {"k": "scientificEditor", "v": "STRING[]", "src": "HAL", "api": "scientificEditor_s"},
                {"k": "series", "v": "STRING", "src": "HAL", "api": "serie_s"},
            ],
        },
        {
            "id": "Company", "label": "Company", "x": 1080, "y": 64, "w": 185, "h": 84, "stroke": "#ea580c",
            "desc": "Subclasse de Organization (ROR types contains 'company').",
            "attrs": [
                {"k": "siren", "v": "STRING", "src": "SCANR", "api": "externalIds[siren]"},
                {"k": "type", "v": "'company'", "src": "ROR", "api": "types[]"},
            ],
        },
        {
            "id": "University", "label": "University", "x": 1285, "y": 64, "w": 185, "h": 84, "stroke": "#f97316",
            "desc": "Subclasse de Organization (ROR types contains 'education').",
            "attrs": [
                {"k": "type", "v": "'education'", "src": "ROR", "api": "types[]"},
                {"k": "uai / ror", "v": "STRING", "src": "ROR", "api": "id (https://ror.org/...)"},
            ],
        },
        {
            "id": "Laboratory", "label": "Laboratory", "x": 1490, "y": 64, "w": 185, "h": 84, "stroke": "#84cc16",
            "desc": "Subclasse de Organization (ROR types contains 'facility'), ligado à University via associatedWith/partOf.",
            "attrs": [
                {"k": "rnsr", "v": "STRING", "src": "HAL", "api": "structCode_s / RNSR"},
                {"k": "parentRor", "v": "URI[]", "src": "ROR", "api": "relationships[type=parent]"},
            ],
        },
        {
            "id": "FundingAgency", "label": "Funding Agency", "x": 1695, "y": 64, "w": 185, "h": 84, "stroke": "#f59e0b",
            "desc": "Subclasse de Organization (ROR types contains 'funder').",
            "attrs": [
                {"k": "type", "v": "'funder'", "src": "ROR", "api": "types[]"},
                {"k": "fundref", "v": "STRING", "src": "ROR", "api": "external_ids[fundref]"},
            ],
        },
        {
            "id": "CallForProject", "label": "Call for Project", "x": 1080, "y": 236, "w": 260, "h": 138, "stroke": "#c084fc",
            "desc": "Chamada / financiamento detalhado do projeto (OpenAlex Award + referência HAL ANR).",
            "attrs": [
                {"k": "reference", "v": "STRING", "src": "HAL", "api": "anrProjectReference_s"},
                {"k": "openalexAwardId", "v": "STRING", "src": "OALEX", "api": "/awards/{id} -> id"},
                {"k": "scheme", "v": "STRING", "src": "OALEX", "api": "/awards -> funder_scheme"},
                {"k": "amount / currency", "v": "DOUBLE / STR", "src": "OALEX", "api": "/awards -> amount, currency"},
                {"k": "startDate / endDate", "v": "DATE", "src": "OALEX", "api": "/awards -> start_date, end_date"},
            ],
        },
        {
            "id": "Organization", "label": "Organization", "x": 1490, "y": 236, "w": 260, "h": 156, "stroke": "#fb923c",
            "desc": "Superclasse de instituições — ROR API v2 é a fonte única autoritativa (structRorId_s no HAL).",
            "attrs": [
                {"k": "rorId", "v": "URI (PK)", "src": "ROR", "api": "/v2/organizations -> id"},
                {"k": "name", "v": "STRING", "src": "ROR", "api": "names[ror_display].value"},
                {"k": "acronym", "v": "STRING", "src": "ROR", "api": "names[acronym].value"},
                {"k": "city / country", "v": "STRING", "src": "ROR", "api": "locations[].geonames_details"},
                {"k": "isni / wikidata", "v": "STRING", "src": "ROR", "api": "external_ids[]"},
                {"k": "status", "v": "STRING", "src": "ROR", "api": "status (active/inactive)"},
            ],
        },
        {
            "id": "Project", "label": "Project", "x": 1080, "y": 460, "w": 260, "h": 138, "stroke": "#e07a7a",
            "desc": "Projeto de pesquisa financiado (OpenAIRE search/projects + vínculo HAL anrProjectReference_s).",
            "attrs": [
                {"k": "reference", "v": "STRING (PK)", "src": "OAIRE", "api": "oaf:project -> code"},
                {"k": "acronym", "v": "STRING", "src": "OAIRE", "api": "oaf:project -> acronym"},
                {"k": "title", "v": "STRING", "src": "OAIRE", "api": "oaf:project -> title"},
                {"k": "summary", "v": "STRING", "src": "OAIRE", "api": "oaf:project -> summary"},
                {"k": "startDate / endDate", "v": "DATE", "src": "OAIRE", "api": "oaf:project -> startdate, enddate"},
            ],
        },
        {
            "id": "Domain", "label": "Domain (HAL Hierarchy)", "x": 1490, "y": 460, "w": 260, "h": 120, "stroke": "#818cf8",
            "desc": "Hierarquia de domínios científicos do HAL Open Science (domain_s: 0.* ← 1.* ← 2.*).",
            "attrs": [
                {"k": "domainCode", "v": "STRING (PK)", "src": "HAL", "api": "domain_s / domainAllCode_s"},
                {"k": "name", "v": "STRING", "src": "HAL", "api": "Referencial HAL (fr / en)"},
                {"k": "level", "v": "INT (0, 1, 2)", "src": "HAL", "api": "Prefixo de domain_s (0.*, 1.*)"},
                {"k": "scheme", "v": "'HAL'", "src": "HAL", "api": "Taxonomia HAL Open Science"},
            ],
        },
        {
            "id": "PersonAffiliation", "label": "Person - Affiliation", "x": 1080, "y": 694, "w": 260, "h": 102, "stroke": "#2dd4bf",
            "desc": "Nó contextual temporal que conecta Project, Publication, Person e Organization com o papel (role) e ordem de autoria (authorRank).",
            "attrs": [
                {"k": "affiliationDate", "v": "DATE", "src": "HAL", "api": "publicationDate_s / producedDate_s"},
                {"k": "role", "v": "leader | member", "src": "OALEX", "api": "lead_investigator ? leader : member"},
                {"k": "authorRank", "v": "INT", "src": "HAL", "api": "Índice em authFullName_s[]"},
            ],
        },
        {
            "id": "Person", "label": "Person (Author)", "x": 1490, "y": 676, "w": 260, "h": 138, "stroke": "#14b8a6",
            "desc": "Pesquisador / autor identificado no HAL Open Science e verificado via ORCID Public API v3.0.",
            "attrs": [
                {"k": "orcidId", "v": "STRING", "src": "ORCID", "api": "/v3.0/{orcid}/person"},
                {"k": "idHal", "v": "STRING", "src": "HAL", "api": "authIdHal_s"},
                {"k": "fullName", "v": "STRING", "src": "HAL", "api": "authFullName_s"},
                {"k": "firstName / lastName", "v": "STRING", "src": "ORCID", "api": "/v3.0/{orcid}/person -> name"},
                {"k": "isUtcPrimary", "v": "BOOL", "src": "HAL", "api": "structId_i == 93027 (UTC)"},
            ],
        },
    ],
    "edges": [
        # Research Product hierarchy (orthogonal rounded bus)
        {"from": "Data", "to": "ResearchProduct", "label": "subClassOf", "sub": True, "path": "M 150 236 L 150 218 Q 150 210 158 210 L 422 210 Q 430 210 430 202 L 430 184", "lx": 290, "ly": 210},
        {"from": "Software", "to": "ResearchProduct", "label": "subClassOf", "sub": True, "path": "M 480 236 L 480 184", "lx": 480, "ly": 210},
        {"from": "Publication", "to": "ResearchProduct", "label": "subClassOf", "sub": True, "path": "M 810 236 L 810 218 Q 810 210 802 210 L 538 210 Q 530 210 530 202 L 530 184", "lx": 670, "ly": 210},
        # Publication subclasses (clean parallel stepped orthogonal risers)
        {"from": "Patent", "to": "Publication", "label": "subClassOf", "sub": True, "path": "M 590 436 L 714 436 Q 722 436 722 428 L 722 392", "lx": 656, "ly": 436},
        {"from": "JournalArticle", "to": "Publication", "label": "subClassOf", "sub": True, "path": "M 590 575 L 742 575 Q 750 575 750 567 L 750 392", "lx": 668, "ly": 575},
        {"from": "ConferencePaper", "to": "Publication", "label": "subClassOf", "sub": True, "path": "M 590 705 L 770 705 Q 778 705 778 697 L 778 392", "lx": 680, "ly": 705},
        {"from": "BookChapter", "to": "Publication", "label": "subClassOf", "sub": True, "path": "M 590 835 L 798 835 Q 806 835 806 827 L 806 392", "lx": 694, "ly": 835},
        # Publication containers (clean 110px horizontal gap)
        {"from": "JournalArticle", "to": "Journal", "label": "publishedIn", "sub": False, "path": "M 370 575 L 260 575", "lx": 315, "ly": 575},
        {"from": "ConferencePaper", "to": "Conference", "label": "presentedAt", "sub": False, "path": "M 370 705 L 260 705", "lx": 315, "ly": 705},
        {"from": "BookChapter", "to": "Book", "label": "partOf", "sub": False, "path": "M 370 835 L 260 835", "lx": 315, "ly": 835},
        # Organization hierarchy (clean stepped orthogonal bus)
        {"from": "Company", "to": "Organization", "label": "subClassOf", "sub": True, "path": "M 1172 148 L 1172 174 Q 1172 182 1180 182 L 1522 182 Q 1530 182 1530 190 L 1530 236", "lx": 1275, "ly": 182},
        {"from": "University", "to": "Organization", "label": "subClassOf", "sub": True, "path": "M 1377 148 L 1377 194 Q 1377 202 1385 202 L 1562 202 Q 1570 202 1570 210 L 1570 236", "lx": 1465, "ly": 202},
        {"from": "Laboratory", "to": "Organization", "label": "subClassOf", "sub": True, "path": "M 1560 148 L 1560 172 Q 1560 180 1568 180 L 1602 180 Q 1610 180 1610 188 L 1610 236", "lx": 1560, "ly": 168},
        {"from": "Laboratory", "to": "Organization", "label": "associatedWith", "sub": False, "path": "M 1645 148 L 1645 236", "lx": 1645, "ly": 202},
        {"from": "FundingAgency", "to": "Organization", "label": "subClassOf", "sub": True, "path": "M 1787 148 L 1787 174 Q 1787 182 1779 182 L 1708 182 Q 1700 182 1700 190 L 1700 236", "lx": 1765, "ly": 182},
        # FundingAgency -> CallForProject (clean top channel)
        {"from": "FundingAgency", "to": "CallForProject", "label": "awardsCall", "sub": False, "path": "M 1787 64 L 1787 34 Q 1787 26 1779 26 L 1050 26 Q 1042 26 1042 34 L 1042 268 Q 1042 276 1050 276 L 1080 276", "lx": 1415, "ly": 26},
        # CallForProject / Organization / Project core relations
        {"from": "CallForProject", "to": "Organization", "label": "awardsOrganization", "sub": False, "path": "M 1340 296 L 1490 296", "lx": 1415, "ly": 296},
        {"from": "CallForProject", "to": "Project", "label": "fundsProject", "sub": False, "path": "M 1210 374 L 1210 460", "lx": 1210, "ly": 417},
        {"from": "Organization", "to": "Project", "label": "hasProject", "sub": False, "path": "M 1490 348 L 1423 348 Q 1415 348 1415 356 L 1415 478 Q 1415 486 1407 486 L 1340 486", "lx": 1415, "ly": 417},
        {"from": "Organization", "to": "Domain", "label": "hasDomain", "sub": False, "path": "M 1620 392 L 1620 460", "lx": 1620, "ly": 426},
        {"from": "Organization", "to": "Person", "label": "hasMember", "sub": False, "path": "M 1750 314 L 1852 314 Q 1860 314 1860 322 L 1860 737 Q 1860 745 1852 745 L 1750 745", "lx": 1860, "ly": 530},
        # Project -> ResearchProduct (dedicated center channel)
        {"from": "Project", "to": "ResearchProduct", "label": "hasResearchProduct", "sub": False, "path": "M 1080 510 L 1008 510 Q 1000 510 1000 502 L 1000 132 Q 1000 124 992 124 L 600 124", "lx": 1000, "ly": 318},
        {"from": "Project", "to": "Domain", "label": "hasDomain", "sub": False, "path": "M 1340 524 L 1490 524", "lx": 1415, "ly": 524},
        {"from": "Project", "to": "PersonAffiliation", "label": "hasParticipant", "sub": False, "path": "M 1210 598 L 1210 694", "lx": 1210, "ly": 646},
        # Domain hierarchy self-loop & Person research domain
        {"from": "Domain", "to": "Domain", "label": "subDomainOf", "sub": True, "path": "M 1750 480 C 1812 472, 1812 522, 1750 514", "lx": 1800, "ly": 497},
        {"from": "Person", "to": "Domain", "label": "hasResearchDomain", "sub": False, "path": "M 1620 676 L 1620 580", "lx": 1620, "ly": 628},
        # Authorship & temporal affiliation
        {"from": "Publication", "to": "PersonAffiliation", "label": "hasAuthor", "sub": False, "path": "M 870 392 L 870 737 Q 870 745 878 745 L 1080 745", "lx": 970, "ly": 745},
        {"from": "PersonAffiliation", "to": "Person", "label": "hasPerson", "sub": False, "path": "M 1340 745 L 1490 745", "lx": 1415, "ly": 745},
        {"from": "PersonAffiliation", "to": "Organization", "label": "hasOrganization", "sub": False, "path": "M 1340 712 L 1446 712 Q 1454 712 1454 704 L 1454 378 Q 1454 370 1462 370 L 1490 370", "lx": 1454, "ly": 620},
        # Publication -> Domain (clean outer bottom-right channel)
        {"from": "Publication", "to": "Domain", "label": "hasDomain", "sub": False, "path": "M 838 392 L 838 892 Q 838 900 846 900 L 1907 900 Q 1915 900 1915 892 L 1915 554 Q 1915 546 1907 546 L 1750 546", "lx": 1380, "ly": 900},
    ],
}


def _fetch_nodes(conn: kuzu.Connection, table: str) -> list[dict[str, Any]]:
    res = conn.execute(f"MATCH (n:{table}) RETURN n")
    items: list[dict[str, Any]] = []
    while res.has_next():
        raw = res.get_next()[0]
        items.append({k: v for k, v in raw.items() if not k.startswith("_")})
    return items


def _fetch_edges(conn: kuzu.Connection, rel_type: str) -> list[tuple[str, str, str]]:
    res = conn.execute(f"MATCH (a)-[r:{rel_type}]->(b) RETURN a.id, b.id, r.source")
    edges: list[tuple[str, str, str]] = []
    while res.has_next():
        a_id, b_id, src = res.get_next()
        edges.append((str(a_id), str(b_id), str(src or "")))
    return edges


def _short(text: Any, max_len: int = 34) -> str:
    s = str(text or "")
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def build_project_instances_layout(
    conn: kuzu.Connection,
    anr_code: str = "ANR-21-CE33-0012",
    max_pubs: int = 10,
) -> dict[str, Any]:
    """Build a non-overlapping 2D instance diagram for a specific Project in KuzuDB.

    For small projects (e.g. ToICar = 5 pubs), renders 100% of all instances.
    For large projects (e.g. MS2T = 118 pubs, ROBOTEX = 359 pubs), prioritizes Joelle Al Hage's
    publications + leader publications + most recent publications up to `max_pubs`, while reporting
    full KuzuDB totals in `summary`.
    """
    project_id = f"project:{anr_code}"
    cfp_id = f"cfp:{anr_code}"

    # All nodes indexed by ID
    all_projects = {n["id"]: n for n in _fetch_nodes(conn, "Project")}
    all_cfps = {n["id"]: n for n in _fetch_nodes(conn, "CallForProject")}
    all_journals = {n["id"]: n for n in _fetch_nodes(conn, "Journal")}
    all_conferences = {n["id"]: n for n in _fetch_nodes(conn, "Conference")}
    all_books = {n["id"]: n for n in _fetch_nodes(conn, "Book")}
    all_pubs: dict[str, tuple[str, dict[str, Any]]] = {}
    for ptbl in ("JournalArticle", "ConferencePaper", "BookChapter", "Publication"):
        for n in _fetch_nodes(conn, ptbl):
            all_pubs[n["id"]] = (ptbl, n)
    all_domains = {n["id"]: n for n in _fetch_nodes(conn, "Domain")}
    all_authors = {n["id"]: n for n in _fetch_nodes(conn, "Author")}
    all_affs = _fetch_nodes(conn, "Affiliation")
    all_orgs: dict[str, tuple[str, dict[str, Any]]] = {}
    for otbl in ("University", "Laboratory", "FundingAgency", "Company", "Organization"):
        for n in _fetch_nodes(conn, otbl):
            all_orgs[n["id"]] = (otbl, n)

    # All edges
    e_has_rp = _fetch_edges(conn, "HAS_RESEARCH_PRODUCT")
    e_pub_in = _fetch_edges(conn, "PUBLISHED_IN")
    e_pres_at = _fetch_edges(conn, "PRESENTED_AT")
    e_part_of = _fetch_edges(conn, "PART_OF")
    e_supports = _fetch_edges(conn, "SUPPORTS")
    e_awards = _fetch_edges(conn, "AWARDS")
    e_award = _fetch_edges(conn, "AWARD")
    e_part_proj = _fetch_edges(conn, "PARTICIPATES_IN_PROJECT")
    e_covers = _fetch_edges(conn, "COVERS_DOMAIN")
    e_targets = _fetch_edges(conn, "TARGETS_DOMAIN")
    e_subdom = _fetch_edges(conn, "SUBDOMAIN_OF")
    e_authored = _fetch_edges(conn, "AUTHORED")

    # Filter publications belonging to this project
    proj_pub_ids = [b for a, b, _ in e_has_rp if a == project_id and b in all_pubs]
    total_proj_pubs = len(proj_pub_ids)

    # Identify Joelle Al Hage & leader author IDs so their pubs are always included when capping
    joelle_ids = {aid for aid, a in all_authors.items() if "al hage" in str(a.get("full_name", "")).lower()}
    pub_to_authors: dict[str, set[str]] = {}
    for a, b, _ in e_authored:
        pub_to_authors.setdefault(b, set()).add(a)
    leader_ids = {af["author_id"] for af in all_affs if af.get("publication_id") in set(proj_pub_ids) and af.get("role") == "leader"}

    def _pub_priority(pid: str) -> tuple[int, int, str]:
        auts = pub_to_authors.get(pid, set())
        has_joelle = 0 if (auts & joelle_ids) else 1
        has_leader = 0 if (auts & leader_ids) else 1
        pub_date = str(all_pubs[pid][1].get("publication_date") or "")
        return (has_joelle, has_leader, "" if not pub_date else chr(255) * 0 + pub_date)

    # Sort: Joelle's pubs first, then leader's pubs, then newest date
    proj_pub_ids_sorted = sorted(
        proj_pub_ids,
        key=lambda pid: (
            0 if (pub_to_authors.get(pid, set()) & joelle_ids) else 1,
            0 if (pub_to_authors.get(pid, set()) & leader_ids) else 1,
            -int(all_pubs[pid][1].get("publication_year") or 0),
            pid,
        ),
    )
    selected_pub_ids = set(proj_pub_ids_sorted[:max_pubs])

    # Collect connected containers, authors, affiliations, domains, orgs for the selected pubs + project
    sel_journals: list[dict[str, Any]] = []
    sel_confs: list[dict[str, Any]] = []
    sel_books: list[dict[str, Any]] = []
    seen_containers: set[str] = set()
    for a, b, _ in e_pub_in:
        if a in selected_pub_ids and b in all_journals and b not in seen_containers:
            sel_journals.append(all_journals[b])
            seen_containers.add(b)
    for a, b, _ in e_pres_at:
        if a in selected_pub_ids and b in all_conferences and b not in seen_containers:
            sel_confs.append(all_conferences[b])
            seen_containers.add(b)
    for a, b, _ in e_part_of:
        if a in selected_pub_ids and b in all_books and b not in seen_containers:
            sel_books.append(all_books[b])
            seen_containers.add(b)

    sel_dom_ids: set[str] = set()
    for a, b, _ in e_covers:
        if a in selected_pub_ids and b in all_domains:
            sel_dom_ids.add(b)
    for a, b, _ in e_subdom:
        if a in sel_dom_ids and b in all_domains:
            sel_dom_ids.add(b)
    # Limit domains to 8 for readability
    sel_domains = sorted(
        [all_domains[d] for d in sel_dom_ids],
        key=lambda d: (d["id"].split(":")[-1].split(".")[0], d.get("level", "")),
    )[:8]
    sel_dom_ids = {d["id"] for d in sel_domains}

    # Authors of selected pubs
    sel_author_ids: set[str] = set()
    for pid in selected_pub_ids:
        sel_author_ids.update(pub_to_authors.get(pid, set()))
    # Affiliations for this project's selected pubs
    proj_affs = [af for af in all_affs if af.get("publication_id") in selected_pub_ids and af.get("author_id") in sel_author_ids]
    aff_by_author: dict[str, list[dict[str, Any]]] = {}
    for af in proj_affs:
        aff_by_author.setdefault(af["author_id"], []).append(af)

    # Sort authors: leader first, then Joelle Al Hage, then alphabetical (cap at 14 for readability)
    sorted_authors = sorted(
        [all_authors[aid] for aid in sel_author_ids if aid in all_authors],
        key=lambda a: (
            0 if any(af.get("role") == "leader" for af in aff_by_author.get(a["id"], [])) else 1,
            0 if a["id"] in joelle_ids else 1,
            a.get("full_name", ""),
        ),
    )[:14]
    sel_author_ids = {a["id"] for a in sorted_authors}

    # Organizations: awarded, participating, or affiliated with selected authors
    sel_org_ids: set[str] = set()
    for a, b, _ in e_award:
        if a == cfp_id and b in all_orgs:
            sel_org_ids.add(b)
    for a, b, _ in e_part_proj:
        if b == project_id and a in all_orgs:
            sel_org_ids.add(a)
    for aid in sel_author_ids:
        for af in aff_by_author.get(aid, []):
            if af["organization_id"] in all_orgs:
                sel_org_ids.add(af["organization_id"])
    # Always include ANR if present
    anr_id = "org:ror:00rbzpz17"
    if anr_id in all_orgs:
        sel_org_ids.add(anr_id)

    nodes: list[dict[str, Any]] = []
    node_pos: dict[str, tuple[int, int, int, int]] = {}

    def add_card(
        nid: str,
        cls_label: str,
        title: str,
        x: int,
        y: int,
        w: int,
        stroke: str,
        attrs: list[dict[str, str]],
        desc: str = "",
    ) -> None:
        h = max(82, 40 + len(attrs) * 17 + 8)
        nodes.append(
            {
                "id": nid,
                "classLabel": cls_label,
                "label": title,
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "stroke": stroke,
                "desc": desc or f"Instância real de {cls_label} no KuzuDB.",
                "attrs": attrs,
            }
        )
        node_pos[nid] = (x, y, w, h)

    # Col 1 (x=30): Containers
    y_cur = 40
    for j in sel_journals:
        add_card(
            j["id"], "Journal", f"Journal: {_short(j.get('title'), 24)}", 30, y_cur, 245, TABLE_STYLE["Journal"],
            [
                {"k": "title", "v": _short(j.get("title"), 26), "src": j.get("source", "HAL"), "api": "journalTitle_s"},
                {"k": "issn", "v": str(j.get("issn") or "—"), "src": j.get("source", "HAL"), "api": "journalIssn_s"},
                {"k": "publisher", "v": str(j.get("publisher") or "—"), "src": j.get("source", "HAL"), "api": "journalPublisher_s"},
            ],
        )
        y_cur += 130
    for cf in sel_confs:
        add_card(
            cf["id"], "Conference", f"Conference: {_short(cf.get('title'), 20)}", 30, y_cur, 245, TABLE_STYLE["Conference"],
            [
                {"k": "title", "v": _short(cf.get("title"), 26), "src": cf.get("source", "HAL"), "api": "conferenceTitle_s"},
                {"k": "startDate", "v": str(cf.get("start_date") or "—"), "src": cf.get("source", "HAL"), "api": "conferenceStartDate_s"},
                {"k": "country", "v": str(cf.get("country") or "—"), "src": cf.get("source", "HAL"), "api": "country_s"},
            ],
        )
        y_cur += 130
    for bk in sel_books:
        add_card(
            bk["id"], "Book", f"Book: {_short(bk.get('title'), 22)}", 30, y_cur, 245, TABLE_STYLE["Book"],
            [
                {"k": "title", "v": _short(bk.get("title"), 26), "src": bk.get("source", "HAL"), "api": "bookTitle_s"},
                {"k": "isbn", "v": str(bk.get("isbn") or "—"), "src": bk.get("source", "HAL"), "api": "isbn_s"},
            ],
        )
        y_cur += 115

    # Col 2 (x=365): Publications
    y_cur = 40
    for pid in proj_pub_ids_sorted[:max_pubs]:
        ptbl, p = all_pubs[pid]
        add_card(
            pid, ptbl, f"{ptbl} ({p.get('publication_year') or '—'})", 365, y_cur, 275, TABLE_STYLE.get(ptbl, "#f87171"),
            [
                {"k": "title", "v": _short(p.get("title"), 30), "src": p.get("source", "HAL"), "api": "title_s[0]"},
                {"k": "doi", "v": str(p.get("doi") or "—"), "src": p.get("source", "HAL"), "api": "doiId_s"},
                {"k": "date", "v": str(p.get("publication_date") or "—"), "src": p.get("source", "HAL"), "api": "publicationDate_s"},
                {"k": "uri", "v": _short(p.get("uri"), 28), "src": p.get("source", "HAL"), "api": "uri_s"},
            ],
        )
        y_cur += 148

    # Col 3 (x=745): Call for Project + Project + HAL Domains
    y_cur = 40
    if cfp_id in all_cfps:
        g = all_cfps[cfp_id]
        add_card(
            g["id"], "Call for Project", f"Call for Project: {g.get('reference')}", 745, y_cur, 270, TABLE_STYLE["CallForProject"],
            [
                {"k": "reference", "v": str(g.get("reference")), "src": "HAL", "api": "anrProjectReference_s"},
                {"k": "awardId", "v": str(g.get("openalex_award_id")), "src": "OALEX", "api": "/awards -> id"},
                {"k": "scheme", "v": str(g.get("scheme")), "src": "OALEX", "api": "/awards -> funder_scheme"},
                {"k": "amount", "v": f"{g.get('amount', 0):,.0f} {g.get('currency', 'EUR')}", "src": "OALEX", "api": "/awards -> amount"},
                {"k": "startDate", "v": str(g.get("start_date")), "src": "OALEX", "api": "/awards -> start_date"},
            ],
        )
        y_cur += 165

    if project_id in all_projects:
        proj = all_projects[project_id]
        add_card(
            proj["id"], "Project", f"Project: {proj.get('acronym')}", 745, y_cur, 270, TABLE_STYLE["Project"],
            [
                {"k": "acronym", "v": str(proj.get("acronym")), "src": proj.get("source", "OAIRE"), "api": "search/projects -> acronym"},
                {"k": "reference", "v": str(proj.get("reference")), "src": proj.get("source", "OAIRE"), "api": "search/projects -> code"},
                {"k": "title", "v": _short(proj.get("title"), 30), "src": proj.get("source", "OAIRE"), "api": "search/projects -> title"},
                {"k": "startDate", "v": str(proj.get("start_date")), "src": proj.get("source", "OAIRE"), "api": "search/projects -> startdate"},
            ],
        )
        y_cur += 155

    for d in sel_domains:
        code = d["id"].replace("domain:hal:", "")
        add_card(
            d["id"], "Domain (HAL)", f"Domain: {code}", 745, y_cur, 270, TABLE_STYLE["Domain"],
            [
                {"k": "code", "v": code, "src": "HAL", "api": "domain_s / domainAllCode_s"},
                {"k": "level", "v": str(d.get("level")), "src": "HAL", "api": "Nível HAL (0 / 1)"},
                {"k": "name", "v": _short(d.get("name"), 30), "src": "HAL", "api": "Referencial HAL"},
            ],
        )
        y_cur += 125

    # Col 4 (x=1125): Person - Affiliation (role) + Col 5 (x=1475): Person / Author
    y_aut = 40
    aff_card_id_by_author: dict[str, str] = {}
    for aut in sorted_authors:
        a_affs = aff_by_author.get(aut["id"], [])
        role = "leader" if any(af.get("role") == "leader" for af in a_affs) else "member"
        dates = sorted({str(af.get("affiliation_date") or "") for af in a_affs if af.get("affiliation_date")})
        date_span = f"{dates[0]} → {dates[-1]}" if len(dates) > 1 else (dates[0] if dates else "—")
        aff_card_id = f"aff_summary:{anr_code}:{aut['id']}"
        aff_card_id_by_author[aut["id"]] = aff_card_id

        ranks = sorted({int(af.get("author_rank") or 0) for af in a_affs if af.get("author_rank")})
        rank_str = ", ".join(f"#{r}" for r in ranks) if ranks else "—"
        add_card(
            aff_card_id, "Person - Affiliation", f"Affiliation ({role.upper()})", 1125, y_aut, 260, TABLE_STYLE["Affiliation"],
            [
                {"k": "role", "v": role, "src": "OALEX" if role == "leader" else "HAL", "api": "lead_investigator ? leader : member"},
                {"k": "authorRank", "v": rank_str, "src": "HAL", "api": "Índice em authFullName_s[]"},
                {"k": "dates", "v": date_span, "src": "HAL", "api": "publicationDate_s"},
                {"k": "records", "v": f"{len(a_affs)} afiliações (pub × org)", "src": "HAL", "api": "AuthorOrganization (KuzuDB)"},
            ],
            desc=f"Agrupamento visual das {len(a_affs)} instâncias de Person-Affiliation de {aut.get('full_name')} no projeto {anr_code}.",
        )

        add_card(
            aut["id"], "Person / Author", f"Person: {aut.get('full_name')}", 1475, y_aut, 260, TABLE_STYLE["Author"],
            [
                {"k": "fullName", "v": str(aut.get("full_name")), "src": "HAL", "api": "authFullName_s"},
                {"k": "orcidId", "v": str(aut.get("orcid_id") or "—"), "src": "ORCID" if aut.get("orcid_id") else "HAL", "api": "/v3.0/{orcid}/person"},
                {"k": "idHal", "v": str(aut.get("id_hal") or "—"), "src": "HAL", "api": "authIdHal_s"},
                {"k": "utcScope", "v": str(aut.get("is_utc_primary")), "src": "HAL", "api": "structId_i == 93027"},
            ],
        )
        y_aut += 142

    # Col 6 (x=1830): Organizations (capped at 12, prioritizing UTC, Heudiasyc, ANR, CNRS)
    priority_orgs = {"org:ror:04y5kwa70", "org:ror:0075hvk77", "org:ror:00rbzpz17", "org:ror:02feahw73"}
    sorted_orgs = sorted(
        [(all_orgs[oid][0], all_orgs[oid][1]) for oid in sel_org_ids if oid in all_orgs],
        key=lambda pair: (0 if pair[1]["id"] in priority_orgs else 1, pair[0], pair[1].get("name", "")),
    )[:12]
    y_org = 40
    for cls_name, o in sorted_orgs:
        add_card(
            o["id"], cls_name, f"{cls_name}: {o.get('acronym') or _short(o.get('name'), 18)}", 1830, y_org, 275, TABLE_STYLE.get(cls_name, "#fb923c"),
            [
                {"k": "name", "v": _short(o.get("name"), 30), "src": "ROR", "api": "names[ror_display]"},
                {"k": "rorId", "v": str(o.get("ror") or "—").replace("https://ror.org/", "ror:"), "src": "ROR", "api": "/v2/organizations -> id"},
                {"k": "city / country", "v": f"{o.get('city') or '—'} / {o.get('country') or '—'}", "src": "ROR", "api": "locations[].geonames_details"},
                {"k": "status", "v": str(o.get("status") or "active"), "src": "ROR", "api": "status"},
            ],
        )
        y_org += 150

    # Edges between rendered cards
    edges: list[dict[str, Any]] = []
    seen_e: set[tuple[str, str, str]] = set()

    def connect(from_id: str, to_id: str, label: str, sub: bool = False) -> None:
        if from_id not in node_pos or to_id not in node_pos:
            return
        sig = (from_id, to_id, label)
        if sig in seen_e:
            return
        seen_e.add(sig)
        x1, y1, w1, h1 = node_pos[from_id]
        x2, y2, w2, h2 = node_pos[to_id]
        cx1, cy1 = x1 + w1 / 2, y1 + h1 / 2
        cx2, cy2 = x2 + w2 / 2, y2 + h2 / 2

        if abs(cx1 - cx2) < 40:
            sx, sy = (x1 + w1 - 18, y1 + h1) if cy2 > cy1 else (x1 + w1 - 18, y1)
            tx, ty = (x2 + w2 - 18, y2) if cy2 > cy1 else (x2 + w2 - 18, y2 + h2)
            mx = sx + 28
            path = f"M {sx} {sy} C {mx} {sy}, {mx} {ty}, {tx} {ty}"
            lx, ly = mx + 6, (sy + ty) / 2
        elif cx2 > cx1:
            sx, sy = x1 + w1, cy1
            tx, ty = x2, cy2
            dx = max(40, (tx - sx) * 0.45)
            path = f"M {sx} {sy} C {sx + dx} {sy}, {tx - dx} {ty}, {tx} {ty}"
            lx, ly = (sx + tx) / 2, (sy + ty) / 2
        else:
            sx, sy = x1, cy1
            tx, ty = x2 + w2, cy2
            dx = max(40, (sx - tx) * 0.45)
            path = f"M {sx} {sy} C {sx - dx} {sy}, {tx + dx} {ty}, {tx} {ty}"
            lx, ly = (sx + tx) / 2, (sy + ty) / 2

        edges.append({"from": from_id, "to": to_id, "label": label, "sub": sub, "path": path, "lx": lx, "ly": ly})

    for a, b, _ in e_pub_in:
        connect(a, b, "publishedIn")
    for a, b, _ in e_pres_at:
        connect(a, b, "presentedAt")
    for a, b, _ in e_part_of:
        connect(a, b, "associatedWith" if a in all_orgs else "partOf")
    for a, b, _ in e_has_rp:
        if a == project_id:
            connect(a, b, "hasResearchProduct")
    for a, b, _ in e_awards:
        if b == cfp_id:
            connect(a, b, "awardsCall")
    for a, b, _ in e_supports:
        if b == project_id:
            connect(a, b, "fundsProject")
    for a, b, _ in e_award:
        if a == cfp_id:
            connect(a, b, "awardsOrganization")
    for a, b, _ in e_part_proj:
        if b == project_id:
            connect(a, b, "hasProject")
    for a, b, _ in e_covers:
        if a in selected_pub_ids:
            connect(a, b, "hasDomain")
    for a, b, _ in e_targets:
        if a == project_id:
            connect(a, b, "hasDomain")
    for a, b, _ in e_subdom:
        connect(a, b, "subDomainOf", sub=True)
    for a, b, _ in e_authored:
        if b in selected_pub_ids:
            aff_cid = aff_card_id_by_author.get(a)
            if aff_cid:
                connect(b, aff_cid, "hasAuthor")
                connect(aff_cid, a, "hasPerson")
    for aut in sorted_authors:
        aff_cid = aff_card_id_by_author.get(aut["id"])
        if aff_cid:
            connect(project_id, aff_cid, "hasParticipant")
        org_ids = sorted({af["organization_id"] for af in aff_by_author.get(aut["id"], [])})
        for oid in org_ids:
            if aff_cid:
                connect(aff_cid, oid, "hasOrganization")
            connect(oid, aut["id"], "hasMember")

    proj_meta = all_projects.get(project_id, {})
    return {
        "reference": anr_code,
        "acronym": str(proj_meta.get("acronym") or anr_code),
        "title": str(proj_meta.get("title") or ""),
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "authors": len(sorted_authors),
            "publications": len(selected_pub_ids),
            "publications_total": total_proj_pubs,
            "containers": len(sel_journals) + len(sel_confs) + len(sel_books),
            "domains": len(sel_domains),
            "organizations": len(sorted_orgs),
            "affiliations_total": len(proj_affs),
        },
    }


def build_combined_joelle_instances_layout(conn: kuzu.Connection) -> dict[str, Any]:
    """Build ONE unified linked instance diagram showing ALL 3 projects (ToICar + MS2T + ROBOTEX)
    connected through Joelle Al Hage, her coauthors, per-project Person-Affiliation roles (leader vs member),
    publications, containers, HAL domains, Call for Projects, and ROR organizations.
    """
    all_projects = {n["id"]: n for n in _fetch_nodes(conn, "Project")}
    all_cfps = {n["id"]: n for n in _fetch_nodes(conn, "CallForProject")}
    all_journals = {n["id"]: n for n in _fetch_nodes(conn, "Journal")}
    all_conferences = {n["id"]: n for n in _fetch_nodes(conn, "Conference")}
    all_books = {n["id"]: n for n in _fetch_nodes(conn, "Book")}
    all_pubs: dict[str, tuple[str, dict[str, Any]]] = {}
    for ptbl in ("JournalArticle", "ConferencePaper", "BookChapter", "Publication"):
        for n in _fetch_nodes(conn, ptbl):
            all_pubs[n["id"]] = (ptbl, n)
    all_domains = {n["id"]: n for n in _fetch_nodes(conn, "Domain")}
    all_authors = {n["id"]: n for n in _fetch_nodes(conn, "Author")}
    all_affs = _fetch_nodes(conn, "Affiliation")
    all_orgs: dict[str, tuple[str, dict[str, Any]]] = {}
    for otbl in ("University", "Laboratory", "FundingAgency", "Company", "Organization"):
        for n in _fetch_nodes(conn, otbl):
            all_orgs[n["id"]] = (otbl, n)

    e_has_rp = _fetch_edges(conn, "HAS_RESEARCH_PRODUCT")
    e_pub_in = _fetch_edges(conn, "PUBLISHED_IN")
    e_pres_at = _fetch_edges(conn, "PRESENTED_AT")
    e_part_of = _fetch_edges(conn, "PART_OF")
    e_supports = _fetch_edges(conn, "SUPPORTS")
    e_awards = _fetch_edges(conn, "AWARDS")
    e_award = _fetch_edges(conn, "AWARD")
    e_part_proj = _fetch_edges(conn, "PARTICIPATES_IN_PROJECT")
    e_covers = _fetch_edges(conn, "COVERS_DOMAIN")
    e_targets = _fetch_edges(conn, "TARGETS_DOMAIN")
    e_subdom = _fetch_edges(conn, "SUBDOMAIN_OF")
    e_authored = _fetch_edges(conn, "AUTHORED")

    # Include ALL publications across the 3 compact projects (ToICar + PRETIV + TAURUS)
    joelle_ids = {aid for aid, a in all_authors.items() if "al hage" in str(a.get("full_name", "")).lower()}
    pub_to_projects: dict[str, set[str]] = {}
    for a, b, _ in e_has_rp:
        pub_to_projects.setdefault(b, set()).add(a)
    pub_to_authors: dict[str, set[str]] = {}
    for a, b, _ in e_authored:
        pub_to_authors.setdefault(b, set()).add(a)
    selected_pub_ids: set[str] = set(all_pubs.keys())

    sorted_pub_ids = sorted(
        selected_pub_ids,
        key=lambda pid: (
            0 if "project:ANR-21-CE33-0012" in pub_to_projects.get(pid, set()) else 1,
            0 if pub_to_projects.get(pid) else 1,
            -int(all_pubs[pid][1].get("publication_year") or 0),
            pid,
        ),
    )[:24]
    selected_pub_ids = set(sorted_pub_ids)
    # In mass-scale UTC databases, scope initial projects/CFPs to the selected seed publications
    if len(all_projects) > 6:
        seed_proj_ids = {p for pid in selected_pub_ids for p in pub_to_projects.get(pid, set())}
        if seed_proj_ids:
            all_projects = {k: v for k, v in all_projects.items() if k in seed_proj_ids}
            allowed_cfps = {a for a, b, _ in e_supports if b in seed_proj_ids}
            all_cfps = {k: v for k, v in all_cfps.items() if k in allowed_cfps}

    # Containers for selected pubs
    sel_journals, sel_confs, sel_books = [], [], []
    seen_c: set[str] = set()
    for a, b, _ in e_pub_in:
        if a in selected_pub_ids and b in all_journals and b not in seen_c:
            sel_journals.append(all_journals[b]); seen_c.add(b)
    for a, b, _ in e_pres_at:
        if a in selected_pub_ids and b in all_conferences and b not in seen_c:
            sel_confs.append(all_conferences[b]); seen_c.add(b)
    for a, b, _ in e_part_of:
        if a in selected_pub_ids and b in all_books and b not in seen_c:
            sel_books.append(all_books[b]); seen_c.add(b)

    # HAL Domains for selected pubs + their parents
    sel_dom_ids: set[str] = set()
    for a, b, _ in e_covers:
        if a in selected_pub_ids and b in all_domains:
            sel_dom_ids.add(b)
    for a, b, _ in e_subdom:
        if a in sel_dom_ids and b in all_domains:
            sel_dom_ids.add(b)
    sel_domains = sorted(
        [all_domains[d] for d in sel_dom_ids],
        key=lambda d: (d["id"].split(":")[-1].split(".")[0], d.get("level", "")),
    )

    # Authors of selected pubs
    sel_author_ids: set[str] = set()
    for pid in selected_pub_ids:
        sel_author_ids.update(pub_to_authors.get(pid, set()))
    sorted_authors = sorted(
        [all_authors[aid] for aid in sel_author_ids if aid in all_authors],
        key=lambda a: (0 if a["id"] in joelle_ids else 1, a.get("full_name", "")),
    )

    # Group affiliations per (author_id, project_id) so leader vs member across projects is crystal clear!
    aff_by_author_proj: dict[tuple[str, str], list[dict[str, Any]]] = {}
    aff_by_author: dict[str, list[dict[str, Any]]] = {}
    for af in all_affs:
        if af.get("publication_id") in selected_pub_ids and af.get("author_id") in sel_author_ids:
            aff_by_author.setdefault(af["author_id"], []).append(af)
            for pid_proj in pub_to_projects.get(af["publication_id"], set()):
                aff_by_author_proj.setdefault((af["author_id"], pid_proj), []).append(af)

    nodes: list[dict[str, Any]] = []
    node_pos: dict[str, tuple[int, int, int, int]] = {}

    def add_card(
        nid: str,
        cls_label: str,
        title: str,
        x: int,
        y: int,
        w: int,
        stroke: str,
        attrs: list[dict[str, str]],
        desc: str = "",
    ) -> None:
        h = max(82, 40 + len(attrs) * 17 + 8)
        nodes.append(
            {
                "id": nid,
                "classLabel": cls_label,
                "label": title,
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "stroke": stroke,
                "desc": desc or f"Instância real de {cls_label} no KuzuDB.",
                "attrs": attrs,
            }
        )
        node_pos[nid] = (x, y, w, h)

    # Col 1 (x=30): Containers
    y_cur = 35
    for j in sel_journals:
        add_card(
            j["id"], "Journal", f"Journal: {_short(j.get('title'), 24)}", 30, y_cur, 245, TABLE_STYLE["Journal"],
            [
                {"k": "title", "v": _short(j.get("title"), 26), "src": "HAL", "api": "journalTitle_s"},
                {"k": "issn", "v": str(j.get("issn") or "—"), "src": "HAL", "api": "journalIssn_s"},
                {"k": "publisher", "v": str(j.get("publisher") or "—"), "src": "HAL", "api": "journalPublisher_s"},
            ],
        )
        y_cur += 126
    for cf in sel_confs:
        add_card(
            cf["id"], "Conference", f"Conference: {_short(cf.get('title'), 20)}", 30, y_cur, 245, TABLE_STYLE["Conference"],
            [
                {"k": "title", "v": _short(cf.get("title"), 26), "src": "HAL", "api": "conferenceTitle_s"},
                {"k": "startDate", "v": str(cf.get("start_date") or "—"), "src": "HAL", "api": "conferenceStartDate_s"},
                {"k": "country", "v": str(cf.get("country") or "—"), "src": "HAL", "api": "country_s"},
            ],
        )
        y_cur += 126
    for bk in sel_books:
        add_card(
            bk["id"], "Book", f"Book: {_short(bk.get('title'), 22)}", 30, y_cur, 245, TABLE_STYLE["Book"],
            [
                {"k": "title", "v": _short(bk.get("title"), 26), "src": "HAL", "api": "bookTitle_s"},
                {"k": "isbn", "v": str(bk.get("isbn") or "—"), "src": "HAL", "api": "isbn_s"},
            ],
        )
        y_cur += 110

    # Col 2 (x=365): Publications across all 3 projects
    y_cur = 35
    for pid in sorted_pub_ids:
        ptbl, p = all_pubs[pid]
        p_acrs = ", ".join(
            sorted(str(all_projects[pr].get("acronym") or pr) for pr in pub_to_projects.get(pid, set()) if pr in all_projects)
        )
        add_card(
            pid, ptbl, f"{ptbl} ({p.get('publication_year') or '—'}) [{p_acrs}]", 365, y_cur, 285, TABLE_STYLE.get(ptbl, "#f87171"),
            [
                {"k": "title", "v": _short(p.get("title"), 30), "src": "HAL", "api": "title_s[0]"},
                {"k": "doi", "v": str(p.get("doi") or "—"), "src": "HAL", "api": "doiId_s"},
                {"k": "date", "v": str(p.get("publication_date") or "—"), "src": "HAL", "api": "publicationDate_s"},
                {"k": "uri", "v": _short(p.get("uri"), 28), "src": "HAL", "api": "uri_s"},
            ],
        )
        y_cur += 145

    # Col 3 (x=755): ALL 3 Call for Projects + ALL 3 Projects + HAL Domains
    y_cur = 35
    sorted_projs = sorted(
        all_projects.values(),
        key=lambda p: (0 if p.get("reference") == "ANR-21-CE33-0012" else 1, str(p.get("acronym") or "")),
    )
    for proj in sorted_projs:
        ref = str(proj.get("reference") or "")
        cfp = all_cfps.get(f"cfp:{ref}")
        if cfp:
            add_card(
                cfp["id"], "Call for Project", f"Call for Project: {ref}", 755, y_cur, 275, TABLE_STYLE["CallForProject"],
                [
                    {"k": "reference", "v": ref, "src": "HAL", "api": "anrProjectReference_s"},
                    {"k": "awardId", "v": str(cfp.get("openalex_award_id")), "src": "OALEX", "api": "/awards -> id"},
                    {"k": "scheme", "v": str(cfp.get("scheme")), "src": "OALEX", "api": "/awards -> funder_scheme"},
                    {"k": "amount", "v": f"{cfp.get('amount', 0):,.0f} {cfp.get('currency', 'EUR')}", "src": "OALEX", "api": "/awards -> amount"},
                ],
            )
            y_cur += 142
        add_card(
            proj["id"], "Project", f"Project: {proj.get('acronym')}", 755, y_cur, 275, TABLE_STYLE["Project"],
            [
                {"k": "acronym", "v": str(proj.get("acronym")), "src": proj.get("source", "OAIRE"), "api": "search/projects -> acronym"},
                {"k": "reference", "v": ref, "src": proj.get("source", "OAIRE"), "api": "search/projects -> code"},
                {"k": "title", "v": _short(proj.get("title"), 30), "src": proj.get("source", "OAIRE"), "api": "search/projects -> title"},
                {"k": "startDate", "v": str(proj.get("start_date")), "src": proj.get("source", "OAIRE"), "api": "search/projects -> startdate"},
            ],
        )
        y_cur += 148

    for d in sel_domains:
        code = d["id"].replace("domain:hal:", "")
        add_card(
            d["id"], "Domain (HAL)", f"Domain: {code}", 755, y_cur, 275, TABLE_STYLE["Domain"],
            [
                {"k": "code", "v": code, "src": "HAL", "api": "domain_s / domainAllCode_s"},
                {"k": "level", "v": str(d.get("level")), "src": "HAL", "api": "Nível HAL (0 / 1)"},
                {"k": "name", "v": _short(d.get("name"), 30), "src": "HAL", "api": "Referencial HAL"},
            ],
        )
        y_cur += 120

    # Col 4 (x=1140): Per-(Author, Project) Person-Affiliation cards (shows leader vs member across projects!)
    y_aff = 35
    aff_card_by_ap: dict[tuple[str, str], str] = {}
    for aut in sorted_authors:
        for proj in sorted_projs:
            a_affs = aff_by_author_proj.get((aut["id"], proj["id"]))
            if not a_affs:
                continue
            role = "leader" if any(af.get("role") == "leader" for af in a_affs) else "member"
            dates = sorted({str(af.get("affiliation_date") or "") for af in a_affs if af.get("affiliation_date")})
            date_span = f"{dates[0]} → {dates[-1]}" if len(dates) > 1 else (dates[0] if dates else "—")
            acr = str(proj.get("acronym") or proj.get("reference"))
            cid = f"aff_ap:{aut['id']}:{proj['id']}"
            aff_card_by_ap[(aut["id"], proj["id"])] = cid
            ranks = sorted({int(af.get("author_rank") or 0) for af in a_affs if af.get("author_rank")})
            rank_str = ", ".join(f"#{r}" for r in ranks) if ranks else "—"
            add_card(
                cid, "Person - Affiliation", f"Affiliation ({role.upper()} · {acr})", 1140, y_aff, 275, TABLE_STYLE["Affiliation"],
                [
                    {"k": "person", "v": _short(aut.get("full_name"), 26), "src": "HAL", "api": "authFullName_s"},
                    {"k": "role", "v": role, "src": "OALEX" if role == "leader" else "HAL", "api": "lead_investigator ? leader : member"},
                    {"k": "authorRank", "v": rank_str, "src": "HAL", "api": "Índice em authFullName_s[]"},
                    {"k": "dates", "v": date_span, "src": "HAL", "api": "publicationDate_s"},
                ],
            )
            y_aff += 140

    # Col 5 (x=1520): All Authors (Persons)
    y_aut = 35
    for aut in sorted_authors:
        projs_for_aut = [
            str(all_projects[pr].get("acronym") or pr)
            for pr in sorted(all_projects)
            if (aut["id"], pr) in aff_card_by_ap
        ]
        add_card(
            aut["id"], "Person / Author", f"Person: {aut.get('full_name')}", 1520, y_aut, 265, TABLE_STYLE["Author"],
            [
                {"k": "fullName", "v": str(aut.get("full_name")), "src": "HAL", "api": "authFullName_s"},
                {"k": "orcidId", "v": str(aut.get("orcid_id") or "—"), "src": "ORCID" if aut.get("orcid_id") else "HAL", "api": "/v3.0/{orcid}/person"},
                {"k": "idHal", "v": str(aut.get("id_hal") or "—"), "src": "HAL", "api": "authIdHal_s"},
                {"k": "projects", "v": ", ".join(projs_for_aut) or "—", "src": "HAL", "api": "HAS_PARTICIPANT"},
            ],
        )
        y_aut += 145

    # Col 6 (x=1885): Organizations actually connected to these 3 projects or rendered authors
    sel_org_ids: set[str] = {"org:ror:00rbzpz17"}
    for a, b, _ in e_award:
        if b in all_orgs:
            sel_org_ids.add(b)
    for a, b, _ in e_part_proj:
        if a in all_orgs:
            sel_org_ids.add(a)
    for aut in sorted_authors:
        for af in aff_by_author.get(aut["id"], []):
            if af["organization_id"] in all_orgs:
                sel_org_ids.add(af["organization_id"])
    priority_orgs = {"org:ror:04y5kwa70", "org:ror:0075hvk77", "org:ror:00rbzpz17", "org:ror:02feahw73"}
    sorted_sel_orgs = sorted(
        [all_orgs[oid] for oid in sel_org_ids if oid in all_orgs],
        key=lambda pair: (0 if pair[1]["id"] in priority_orgs else 1, pair[0], pair[1].get("name", "")),
    )[:14]
    y_org = 35
    for cls_name, o in sorted_sel_orgs:
        add_card(
            o["id"], cls_name, f"{cls_name}: {o.get('acronym') or _short(o.get('name'), 18)}", 1885, y_org, 275, TABLE_STYLE.get(cls_name, "#fb923c"),
            [
                {"k": "name", "v": _short(o.get("name"), 30), "src": "ROR", "api": "names[ror_display]"},
                {"k": "rorId", "v": str(o.get("ror") or "—").replace("https://ror.org/", "ror:"), "src": "ROR", "api": "/v2/organizations -> id"},
                {"k": "city / country", "v": f"{o.get('city') or '—'} / {o.get('country') or '—'}", "src": "ROR", "api": "locations[].geonames_details"},
                {"k": "status", "v": str(o.get("status") or "active"), "src": "ROR", "api": "status"},
            ],
        )
        y_org += 150

    edges: list[dict[str, Any]] = []
    seen_e: set[tuple[str, str, str]] = set()

    def connect(from_id: str, to_id: str, label: str, sub: bool = False) -> None:
        if from_id not in node_pos or to_id not in node_pos:
            return
        sig = (from_id, to_id, label)
        if sig in seen_e:
            return
        seen_e.add(sig)
        x1, y1, w1, h1 = node_pos[from_id]
        x2, y2, w2, h2 = node_pos[to_id]
        cx1, cy1 = x1 + w1 / 2, y1 + h1 / 2
        cx2, cy2 = x2 + w2 / 2, y2 + h2 / 2
        if abs(cx1 - cx2) < 40:
            sx, sy = (x1 + w1 - 18, y1 + h1) if cy2 > cy1 else (x1 + w1 - 18, y1)
            tx, ty = (x2 + w2 - 18, y2) if cy2 > cy1 else (x2 + w2 - 18, y2 + h2)
            mx = sx + 28
            path = f"M {sx} {sy} C {mx} {sy}, {mx} {ty}, {tx} {ty}"
            lx, ly = mx + 6, (sy + ty) / 2
        elif cx2 > cx1:
            sx, sy, tx, ty = x1 + w1, cy1, x2, cy2
            dx = max(40, (tx - sx) * 0.45)
            path = f"M {sx} {sy} C {sx + dx} {sy}, {tx - dx} {ty}, {tx} {ty}"
            lx, ly = (sx + tx) / 2, (sy + ty) / 2
        else:
            sx, sy, tx, ty = x1, cy1, x2 + w2, cy2
            dx = max(40, (sx - tx) * 0.45)
            path = f"M {sx} {sy} C {sx - dx} {sy}, {tx + dx} {ty}, {tx} {ty}"
            lx, ly = (sx + tx) / 2, (sy + ty) / 2
        edges.append({"from": from_id, "to": to_id, "label": label, "sub": sub, "path": path, "lx": lx, "ly": ly})

    for a, b, _ in e_pub_in:
        connect(a, b, "publishedIn")
    for a, b, _ in e_pres_at:
        connect(a, b, "presentedAt")
    for a, b, _ in e_part_of:
        connect(a, b, "associatedWith" if a in all_orgs else "partOf")
    for a, b, _ in e_has_rp:
        if b in selected_pub_ids:
            connect(a, b, "hasResearchProduct")
    for a, b, _ in e_awards:
        connect(a, b, "awardsCall")
    for a, b, _ in e_supports:
        connect(a, b, "fundsProject")
    for a, b, _ in e_award:
        connect(a, b, "awardsOrganization")
    for a, b, _ in e_part_proj:
        connect(a, b, "hasProject")
    for a, b, _ in e_covers:
        if a in selected_pub_ids:
            connect(a, b, "hasDomain")
    for a, b, _ in e_targets:
        connect(a, b, "hasDomain")
    for a, b, _ in e_subdom:
        connect(a, b, "subDomainOf", sub=True)
    for a, b, _ in e_authored:
        if b in selected_pub_ids:
            for pid_proj in pub_to_projects.get(b, set()):
                cid = aff_card_by_ap.get((a, pid_proj))
                if cid:
                    connect(b, cid, "hasAuthor")
                    connect(cid, a, "hasPerson")
    for aut in sorted_authors:
        for proj in sorted_projs:
            cid = aff_card_by_ap.get((aut["id"], proj["id"]))
            if cid:
                connect(proj["id"], cid, "hasParticipant")
                for oid in sorted({af["organization_id"] for af in aff_by_author_proj.get((aut["id"], proj["id"]), [])}):
                    connect(cid, oid, "hasOrganization")
        org_ids = sorted({af["organization_id"] for af in aff_by_author.get(aut["id"], [])})
        for oid in org_ids:
            connect(oid, aut["id"], "hasMember")

    return {
        "reference": "ALL_LINKED",
        "acronym": "Todos Linkados (3 Proj.)",
        "title": "ToICar + PRETIV + TAURUS — Todas as Instâncias Reais",
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "authors": len(sorted_authors),
            "publications": len(sorted_pub_ids),
            "publications_total": len(all_pubs),
            "containers": len(sel_journals) + len(sel_confs) + len(sel_books),
            "domains": len(sel_domains),
            "organizations": len(all_orgs),
            "affiliations_total": len(all_affs),
        },
    }


def build_all_projects_instances(conn: kuzu.Connection, max_projects_embed: int = 3) -> dict[str, Any]:
    """Return Schema + unified linked view + up to `max_projects_embed` per-project instance layouts.

    Scale protection: caps pre-embedded project layouts so mass UTC ingestion keeps `toicar_graph.html`
    lightweight while the Cypher Console renders any matching subgraph dynamically on demand.
    """
    projects = _fetch_nodes(conn, "Project")
    projects.sort(key=lambda p: (0 if p.get("reference") == "ANR-21-CE33-0012" else 1, str(p.get("acronym") or "")))
    by_project: list[dict[str, Any]] = [build_combined_joelle_instances_layout(conn)]
    for p in projects[:max_projects_embed]:
        ref = str(p.get("reference") or "")
        if ref:
            by_project.append(build_project_instances_layout(conn, ref))
    return {
        "official": OFFICIAL_SCHEMA,
        "projects": by_project,
    }
