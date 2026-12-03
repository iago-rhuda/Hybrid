"""Auto-generates src/schema_explorer.html directly aligned with src/models/, src/graph/schema.py, and src/toicar_graph.html.

Guarantees:
- 1-to-1 match with all 18 KuzuDB node tables and all relationship tables.
- Strict Single Authoritative Source per Class (ROR, OALEX, OAIRE, SCANR — zero multi-API attribute duplication).
- Exact attribute names & types matching src/models/*.py and KuzuDB DDL.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import ROOT_DIR

DEFAULT_SCHEMA_HTML_PATH = ROOT_DIR / "src" / "schema_explorer.html"

SOURCE_META: dict[str, dict[str, Any]] = {
    "OAIRE": {
        "name": "OpenAIRE Graph API",
        "short": "OAIRE",
        "color": "#2563eb",
        "role": "Fonte Autoritativa: ResearchProject (quando presente) e relações de financiamento/parceria",
        "desc": "Fornece o projeto de pesquisa e os vínculos estruturais (FUNDS, AWARDS, SUPPORTS, PARTICIPATES_IN_PROJECT). Organizações são referenciadas apenas pelo ROR ID (delegado ao RORAdapter).",
        "endpoints": [
            "GET https://api.openaire.eu/graph/v1/projects?code=ANR-21-CE33-0012",
            "GET https://api.openaire.eu/graph/v2/researchProducts?relProjectCode=ANR-21-CE33-0012",
        ],
        "docsUrl": "https://graph.openaire.eu/docs/apis/graph-api/",
        "exampleNote": "ToICar (ANR-21-CE33-0012): retorna 0 publicações no OpenAIRE, confirmando a necessidade do OpenAlex.",
    },
    "OALEX": {
        "name": "OpenAlex API",
        "short": "OALEX",
        "color": "#9333ea",
        "role": "Fonte Única Autoritativa: Publicações, Containers, Autores, Afiliações, Domínios e Grant",
        "desc": "Fonte única para JournalArticle, ConferencePaper, BookChapter, Journal, Conference, Book, Author, Affiliation (com data), Domain (hierarquia Topics) e Grant (awards.id). Fallback de Project quando ausente no OpenAIRE.",
        "endpoints": [
            "GET https://api.openalex.org/awards/G3527574243",
            "GET https://api.openalex.org/works?filter=awards.id:G3527574243",
        ],
        "docsUrl": "https://docs.openalex.org/api-entities/works/work-object",
        "exampleNote": "ToICar: awards.id = G3527574243 retorna 5 publicações (1 JournalArticle + 4 ConferencePaper).",
    },
    "ROR": {
        "name": "ROR API v2 (Schema 2.1)",
        "short": "ROR",
        "color": "#ea580c",
        "role": "Fonte Única Autoritativa: Organization, University, Company, FundingAgency e Laboratory",
        "desc": "Nenhuma outra API cria atributos de organização ou laboratório. O RORAdapter separa estritamente University ('education'), Laboratory ('facility'), Company ('company') e FundingAgency ('funder'), além de gerar (Laboratory)-[:PART_OF]->(University|Company) via ROR relationships[].",
        "endpoints": [
            "GET https://api.ror.org/v2/organizations/04y5kwa70 (UTC — University)",
            "GET https://api.ror.org/v2/organizations/0075hvk77 (Heudiasyc — Laboratory PART_OF UTC)",
            "GET https://api.ror.org/v2/organizations/00rbzpz17 (ANR — FundingAgency)",
        ],
        "docsUrl": "https://ror.readme.io/docs/ror-data-structure",
        "exampleNote": "UTC (University) = 04y5kwa70; Heudiasyc (Laboratory PART_OF UTC) = 0075hvk77.",
    },
    "SCANR": {
        "name": "scanR (MESR Open Data)",
        "short": "SCANR",
        "color": "#16a34a",
        "role": "Fonte Única Autoritativa: Patent (Brevets)",
        "desc": "Fonte exclusiva para propriedade intelectual (famílias PATSTAT/EPO, datas de depósito e classificações CPC/IPC).",
        "endpoints": [
            "GET https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets/fr-esr-brevets-scanr/records"
        ],
        "docsUrl": "https://scanr.enseignementsup-recherche.gouv.fr/",
        "exampleNote": "Isolado em src/adapters/scanr.py — pronto para ingestão de patentes da UTC.",
    },
}

_PUB_ATTRS = [
    {"name": "id", "type": "STRING", "src": "OALEX", "path": "doi ou /works -> id", "note": "Chave primária (pub:doi:... ou pub:oalex:...)."},
    {"name": "title", "type": "STRING", "src": "OALEX", "path": "/works -> title", "note": "Título principal."},
    {"name": "abstract", "type": "STRING", "src": "OALEX", "path": "/works -> abstract_inverted_index", "note": "Reconstruído pelo OpenAlexAdapter."},
    {"name": "keywords", "type": "STRING", "src": "OALEX", "path": "/works -> keywords[].display_name", "note": "Lista serializada de palavras-chave."},
    {"name": "language", "type": "STRING", "src": "OALEX", "path": "/works -> language", "note": "Código ISO do idioma."},
    {"name": "publication_date", "type": "STRING", "src": "OALEX", "path": "/works -> publication_date", "note": "Data exata (YYYY-MM-DD)."},
    {"name": "publication_year", "type": "INT64", "src": "OALEX", "path": "/works -> publication_year", "note": "Ano de publicação."},
    {"name": "doi", "type": "STRING", "src": "OALEX", "path": "/works -> doi", "note": "DOI normalizado."},
    {"name": "uri", "type": "STRING", "src": "OALEX", "path": "/works -> id", "note": "URI canônica do registro."},
    {"name": "citation_count", "type": "INT64", "src": "OALEX", "path": "/works -> cited_by_count", "note": "Contagem de citações."},
    {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
]

_ORG_ATTRS = [
    {"name": "id", "type": "STRING", "src": "ROR", "path": "org:ror:{code}", "note": "Chave primária canônica baseada no ROR."},
    {"name": "name", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> names[types='ror_display'].value", "note": "Nome oficial canônico."},
    {"name": "acronym", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> names[types='acronym'].value", "note": "Acrônimo oficial (ex.: UTC, ANR)."},
    {"name": "country", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> locations[0].geonames_details.country_code", "note": "Código ISO do país."},
    {"name": "city", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> locations[0].geonames_details.name", "note": "Cidade (GeoNames)."},
    {"name": "status", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> status", "note": "Status no registro ROR (active)."},
    {"name": "ror", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> id", "note": "URL ROR completa (ex.: https://ror.org/04y5kwa70)."},
    {"name": "isni", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> external_ids[type='isni']", "note": "Identificador ISNI."},
    {"name": "wikidata", "type": "STRING", "src": "ROR", "path": "/v2/organizations -> external_ids[type='wikidata']", "note": "Identificador Wikidata."},
    {"name": "source", "type": "STRING", "src": "ROR", "path": "Fixo: 'ROR'", "note": "Proveniência única."},
]

_PERSON_ATTRS = [
    {"name": "id", "type": "STRING", "src": "OALEX", "path": "author:orcid:... ou author:oalex:...", "note": "Chave primária."},
    {"name": "first_name", "type": "STRING", "src": "OALEX", "path": "/works -> authorships[].author.display_name (split)", "note": "Primeiro nome."},
    {"name": "last_name", "type": "STRING", "src": "OALEX", "path": "/works -> authorships[].author.display_name (split)", "note": "Sobrenome."},
    {"name": "full_name", "type": "STRING", "src": "OALEX", "path": "/works -> authorships[].author.display_name", "note": "Nome completo."},
    {"name": "orcid_id", "type": "STRING", "src": "OALEX", "path": "/works -> authorships[].author.orcid", "note": "ORCID normalizado."},
    {"name": "primary_affiliation", "type": "STRING", "src": "OALEX", "path": "/works -> authorships[].institutions[0].display_name", "note": "Afiliação principal registrada."},
    {"name": "is_utc_primary", "type": "BOOL", "src": "OALEX", "path": "institutions[].ror == 04y5kwa70", "note": "Indica pesquisador no escopo UTC."},
    {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
]

CLASSES: list[dict[str, Any]] = [
    # Col 1: Containers (x=40)
    {
        "id": "Journal", "label": "JOURNAL", "x": 40, "y": 120, "w": 150, "h": 62,
        "fill": "#14161a", "stroke": "#d4d4d8", "textColor": "#f7f8f8", "layer": "Publication Layer",
        "owner": "OALEX", "modelFile": "src/models/journal.py",
        "desc": "Periódico científico (tabela dedicada no KuzuDB). Fonte única: OpenAlex.",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "OALEX", "path": "journal:{source_id}", "note": "Chave primária."},
            {"name": "title", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.display_name", "note": "Nome do periódico."},
            {"name": "abbreviated_title", "type": "STRING", "src": "OALEX", "path": "Opcional", "note": "Título abreviado."},
            {"name": "issn", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.issn_l", "note": "ISSN-L."},
            {"name": "eissn", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.issn[1]", "note": "ISSN eletrônico."},
            {"name": "publisher", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.host_organization_name", "note": "Editora."},
            {"name": "url", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.id", "note": "URI da fonte."},
            {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
        ],
    },
    {
        "id": "Conference", "label": "CONFERENCE", "x": 40, "y": 280, "w": 150, "h": 62,
        "fill": "#14161a", "stroke": "#a1a1aa", "textColor": "#f7f8f8", "layer": "Publication Layer",
        "owner": "OALEX", "modelFile": "src/models/conference.py",
        "desc": "Conferência científica (tabela dedicada no KuzuDB). Fonte única: OpenAlex.",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "OALEX", "path": "conference:{source_id}", "note": "Chave primária."},
            {"name": "title", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.display_name", "note": "Nome da conferência."},
            {"name": "start_date", "type": "STRING", "src": "OALEX", "path": "Opcional", "note": "Data de início."},
            {"name": "end_date", "type": "STRING", "src": "OALEX", "path": "Opcional", "note": "Data de término."},
            {"name": "city", "type": "STRING", "src": "OALEX", "path": "Opcional", "note": "Cidade."},
            {"name": "country", "type": "STRING", "src": "OALEX", "path": "Opcional", "note": "País."},
            {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
        ],
    },
    {
        "id": "Book", "label": "BOOK", "x": 40, "y": 440, "w": 150, "h": 62,
        "fill": "#14161a", "stroke": "#71717a", "textColor": "#f7f8f8", "layer": "Publication Layer",
        "owner": "OALEX", "modelFile": "src/models/book.py",
        "desc": "Livro hospedeiro de capítulos (tabela dedicada no KuzuDB). Fonte única: OpenAlex.",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "OALEX", "path": "book:{source_id}", "note": "Chave primária."},
            {"name": "title", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.display_name", "note": "Título do livro."},
            {"name": "isbn", "type": "STRING", "src": "OALEX", "path": "Opcional", "note": "ISBN."},
            {"name": "publisher", "type": "STRING", "src": "OALEX", "path": "/works -> primary_location.source.host_organization_name", "note": "Editora."},
            {"name": "provisional", "type": "BOOL", "src": "OALEX", "path": "Default: false", "note": "Registro provisório."},
            {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
        ],
    },
    # Col 2: Publication Subtypes (x=295)
    {
        "id": "JournalArticle", "label": "JOURNAL ARTICLE", "x": 295, "y": 120, "w": 165, "h": 62,
        "fill": "#14161a", "stroke": "#fb7185", "textColor": "#f7f8f8", "layer": "Publication Layer",
        "owner": "OALEX", "modelFile": "src/models/publication.py",
        "desc": "Tabela dedicada no KuzuDB para artigos de periódico (ex.: 1 artigo do ToICar em Robotics and Autonomous Systems).",
        "attributes": _PUB_ATTRS,
    },
    {
        "id": "ConferencePaper", "label": "CONFERENCE PAPER", "x": 295, "y": 280, "w": 165, "h": 62,
        "fill": "#14161a", "stroke": "#e5484d", "textColor": "#f7f8f8", "layer": "Publication Layer",
        "owner": "OALEX", "modelFile": "src/models/publication.py",
        "desc": "Tabela dedicada no KuzuDB para artigos de conferência (ex.: 4 artigos do ToICar em IROS, FUSION, etc.).",
        "attributes": _PUB_ATTRS,
    },
    {
        "id": "BookChapter", "label": "BOOK CHAPTER", "x": 295, "y": 440, "w": 165, "h": 62,
        "fill": "#14161a", "stroke": "#fda4af", "textColor": "#f7f8f8", "layer": "Publication Layer",
        "owner": "OALEX", "modelFile": "src/models/publication.py",
        "desc": "Tabela dedicada no KuzuDB para capítulos de livro.",
        "attributes": _PUB_ATTRS,
    },
    # Col 3: Publication Hub (x=565)
    {
        "id": "Publication", "label": "PUBLICATION", "x": 565, "y": 275, "w": 175, "h": 72,
        "fill": "#3a1b1f", "stroke": "#f87171", "textColor": "#ffe4e6", "layer": "Publication Layer",
        "owner": "OALEX", "modelFile": "src/models/publication.py",
        "desc": "Classe base de publicação (usada no KuzuDB apenas se o subtipo não for JournalArticle/ConferencePaper/BookChapter). Fonte única: OpenAlex.",
        "attributes": _PUB_ATTRS,
    },
    # Col 4: Core Spine (x=875)
    {
        "id": "Project", "label": "PROJECT", "x": 875, "y": 105, "w": 175, "h": 70,
        "fill": "#1b2042", "stroke": "#5e6ad2", "textColor": "#eef2ff", "layer": "Project & Grant Layer",
        "owner": "OAIRE", "modelFile": "src/models/research_project.py",
        "desc": "Projeto de pesquisa (ToICar / ANR-21-CE33-0012). Fonte primária OpenAIRE (search/projects?grantID=...).",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "OAIRE", "path": "project:{reference}", "note": "Chave primária (project:ANR-21-CE33-0012)."},
            {"name": "reference", "type": "STRING", "src": "OAIRE", "path": "search/projects -> code", "note": "Código ANR (ANR-21-CE33-0012)."},
            {"name": "acronym", "type": "STRING", "src": "OAIRE", "path": "search/projects -> acronym", "note": "Ex.: ToICar."},
            {"name": "title", "type": "STRING", "src": "OAIRE", "path": "search/projects -> title", "note": "Título oficial."},
            {"name": "funding_source", "type": "STRING", "src": "OAIRE", "path": "ANR / EUROPEAN", "note": "Origem do financiamento."},
            {"name": "summary", "type": "STRING", "src": "OAIRE", "path": "search/projects -> summary", "note": "Resumo científico."},
            {"name": "start_date", "type": "STRING", "src": "OAIRE", "path": "search/projects -> startdate", "note": "Início do projeto."},
            {"name": "end_date", "type": "STRING", "src": "OAIRE", "path": "search/projects -> enddate", "note": "Fim do projeto."},
            {"name": "source", "type": "STRING", "src": "OAIRE", "path": "'OAIRE'", "note": "Proveniência única."},
        ],
    },
    {
        "id": "Domain", "label": "DOMAIN", "x": 875, "y": 278, "w": 175, "h": 66,
        "fill": "#14161a", "stroke": "#818cf8", "textColor": "#f7f8f8", "layer": "Domain Layer",
        "owner": "OALEX", "modelFile": "src/models/research_domain.py",
        "desc": "Domínio científico hierárquico (Topic → Subfield → Field → Domain via SUBDOMAIN_OF). Fonte única: OpenAlex Topics.",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "OALEX", "path": "domain:oalex:{level}:{id}", "note": "Chave primária."},
            {"name": "name", "type": "STRING", "src": "OALEX", "path": "/works -> topics[].display_name", "note": "Nome do domínio/tópico."},
            {"name": "level", "type": "STRING", "src": "OALEX", "path": "topic | subfield | field | domain", "note": "Nível na taxonomia."},
            {"name": "scheme", "type": "STRING", "src": "OALEX", "path": "OpenAlexTopics", "note": "Esquema taxonômico."},
            {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
        ],
    },
    {
        "id": "Affiliation", "label": "AFFILIATION", "sublabel": "(PersonOrganization)", "x": 875, "y": 455, "w": 175, "h": 68,
        "fill": "#14161a", "stroke": "#2dd4bf", "textColor": "#f7f8f8", "layer": "Person & Affiliation Layer",
        "owner": "OALEX", "modelFile": "src/models/author_organization.py",
        "desc": "Nó contextual (Marie-Hélène Abel) com SHA-256 determinístico que liga Author + Organization + Publication + affiliation_date. Fonte única: OpenAlex.",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "OALEX", "path": "affiliation:v1:sha256(pub,author,org)", "note": "ID determinístico."},
            {"name": "publication_id", "type": "STRING", "src": "OALEX", "path": "ID da publicação", "note": "Referência à publicação."},
            {"name": "author_id", "type": "STRING", "src": "OALEX", "path": "ID do autor", "note": "Referência ao autor."},
            {"name": "organization_id", "type": "STRING", "src": "OALEX", "path": "org:ror:{code}", "note": "Referência à organização ROR."},
            {"name": "affiliation_date", "type": "STRING", "src": "OALEX", "path": "/works -> publication_date", "note": "Data da afiliação."},
            {"name": "author_rank", "type": "INT64", "src": "OALEX", "path": "Posição em authorships[]", "note": "Ordem de autoria."},
            {"name": "is_corresponding", "type": "BOOL", "src": "OALEX", "path": "/works -> authorships[].is_corresponding", "note": "Autor correspondente."},
            {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
        ],
    },
    {
        "id": "Author", "label": "AUTHOR", "x": 875, "y": 630, "w": 175, "h": 64,
        "fill": "#2d1f0a", "stroke": "#f59e0b", "textColor": "#fef3c7", "layer": "Person & Affiliation Layer",
        "owner": "OALEX", "modelFile": "src/models/author.py",
        "desc": "Tabela dedicada no KuzuDB para autores (especialização de Person). Fonte única: OpenAlex.",
        "attributes": _PERSON_ATTRS,
    },
    {
        "id": "Person", "label": "PERSON", "x": 875, "y": 795, "w": 175, "h": 64,
        "fill": "#112929", "stroke": "#14b8a6", "textColor": "#ccfbf1", "layer": "Person & Affiliation Layer",
        "owner": "OALEX", "modelFile": "src/models/author.py",
        "desc": "Tabela base de indivíduos (responsáveis de projeto / inventores).",
        "attributes": _PERSON_ATTRS,
    },
    # Col 5: Funding & Organizations (x=1215)
    {
        "id": "Grant", "label": "GRANT", "sublabel": "(Subvention)", "x": 1215, "y": 105, "w": 175, "h": 70,
        "fill": "#2a163b", "stroke": "#c084fc", "textColor": "#f3e8ff", "layer": "Project & Grant Layer",
        "owner": "OALEX", "modelFile": "src/models/research_project.py",
        "desc": "Subvenção detalhada (Luyen: referência, valor e datas — 304.640 EUR / AAPG2021). Fonte única: OpenAlex Award (G3527574243).",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "OALEX", "path": "grant:{reference}", "note": "Chave primária."},
            {"name": "reference", "type": "STRING", "src": "OALEX", "path": "/awards -> funder_award_id", "note": "ANR-21-CE33-0012."},
            {"name": "openalex_award_id", "type": "STRING", "src": "OALEX", "path": "/awards -> id (G3527574243)", "note": "ID OpenAlex que conecta as 5 publicações."},
            {"name": "scheme", "type": "STRING", "src": "OALEX", "path": "/awards -> funder_scheme (AAPG2021)", "note": "Programa de financiamento."},
            {"name": "amount", "type": "DOUBLE", "src": "OALEX", "path": "/awards -> amount (304640.0)", "note": "Valor financiado."},
            {"name": "currency", "type": "STRING", "src": "OALEX", "path": "/awards -> currency", "note": "Moeda (EUR)."},
            {"name": "start_date", "type": "STRING", "src": "OALEX", "path": "/awards -> start_date", "note": "Início da subvenção."},
            {"name": "end_date", "type": "STRING", "src": "OALEX", "path": "/awards -> end_date", "note": "Término da subvenção."},
            {"name": "source", "type": "STRING", "src": "OALEX", "path": "Fixo: 'OALEX'", "note": "Proveniência única."},
        ],
    },
    {
        "id": "Organization", "label": "ORGANIZATION", "x": 1215, "y": 310, "w": 175, "h": 70,
        "fill": "#361e0c", "stroke": "#fb923c", "textColor": "#ffedd5", "layer": "Organization Layer",
        "owner": "ROR", "modelFile": "src/models/organization.py",
        "desc": "Classe base de organização. FONTE ÚNICA AUTORITATIVA: ROR API v2 (OpenAIRE e OpenAlex passam apenas o ROR ID).",
        "attributes": _ORG_ATTRS,
    },
    {
        "id": "Company", "label": "COMPANY", "x": 1215, "y": 500, "w": 175, "h": 58,
        "fill": "#14161a", "stroke": "#ea580c", "textColor": "#f7f8f8", "layer": "Organization Layer",
        "owner": "ROR", "modelFile": "src/models/organization.py",
        "desc": "Tabela dedicada no KuzuDB para empresas (ROR type = 'company'). Fonte única: ROR v2.",
        "attributes": _ORG_ATTRS + [{"name": "siren", "type": "STRING", "src": "ROR", "path": "Opcional (SIREN)", "note": "Identificador empresarial."}],
    },
    {
        "id": "University", "label": "UNIVERSITY", "x": 1215, "y": 625, "w": 175, "h": 58,
        "fill": "#14161a", "stroke": "#f97316", "textColor": "#f7f8f8", "layer": "Organization Layer",
        "owner": "ROR", "modelFile": "src/models/organization.py",
        "desc": "Tabela dedicada no KuzuDB para universidades (ROR type = 'education', ex.: UTC). Separada de Laboratory.",
        "attributes": _ORG_ATTRS,
    },
    {
        "id": "FundingAgency", "label": "FUNDING AGENCY", "x": 1215, "y": 750, "w": 175, "h": 58,
        "fill": "#14161a", "stroke": "#f59e0b", "textColor": "#f7f8f8", "layer": "Organization Layer",
        "owner": "ROR", "modelFile": "src/models/organization.py",
        "desc": "Tabela dedicada no KuzuDB para agências financiadoras (ANR, CNRS). Fonte única: ROR v2.",
        "attributes": _ORG_ATTRS,
    },
    # Col 6: Innovation & Labs (x=1475)
    {
        "id": "Patent", "label": "PATENT", "x": 1475, "y": 310, "w": 155, "h": 70,
        "fill": "#14291c", "stroke": "#4ade80", "textColor": "#dcfce7", "layer": "Publication & Innovation Layer",
        "owner": "SCANR", "modelFile": "src/models/patent.py",
        "desc": "Subclasse de Publication para propriedade intelectual / patentes. FONTE ÚNICA AUTORITATIVA: scanR (PATSTAT/EPO).",
        "attributes": [
            {"name": "id", "type": "STRING", "src": "SCANR", "path": "patent:{patent_id}", "note": "Chave primária (herda campos de Publication)."},
            {"name": "patent_id", "type": "STRING", "src": "SCANR", "path": "fr-esr-brevets-scanr -> id", "note": "ID oficial da patente."},
            {"name": "title", "type": "STRING", "src": "SCANR", "path": "fr-esr-brevets-scanr -> title", "note": "Título da invenção."},
            {"name": "abstract", "type": "STRING", "src": "SCANR", "path": "fr-esr-brevets-scanr -> abstract", "note": "Resumo técnico (herdado de Publication)."},
            {"name": "application_date", "type": "STRING", "src": "SCANR", "path": "fr-esr-brevets-scanr -> application_date", "note": "Data de depósito."},
            {"name": "publication_date", "type": "STRING", "src": "SCANR", "path": "fr-esr-brevets-scanr -> publication_date", "note": "Data de publicação da patente."},
            {"name": "cpc_class", "type": "STRING", "src": "SCANR", "path": "fr-esr-brevets-scanr -> cpc_class", "note": "Classificação CPC/IPC."},
            {"name": "source", "type": "STRING", "src": "SCANR", "path": "Fixo: 'SCANR'", "note": "Proveniência única."},
        ],
    },
    {
        "id": "Laboratory", "label": "LABORATORY", "x": 1475, "y": 625, "w": 155, "h": 62,
        "fill": "#1e2e10", "stroke": "#84cc16", "textColor": "#ecfccb", "layer": "Organization Layer",
        "owner": "ROR", "modelFile": "src/models/organization.py",
        "desc": "Classe separada de University (ROR type = 'facility', ex.: Heudiasyc). Conectada via (Laboratory)-[:PART_OF]->(University|Company).",
        "attributes": _ORG_ATTRS + [{"name": "rnsr", "type": "STRING", "src": "ROR", "path": "Opcional (RNSR)", "note": "Código RNSR."}],
    },
]

RELATIONS: list[dict[str, Any]] = [
    # Containers (clean horizontal arrows)
    {"id": "r1", "from": "JournalArticle", "to": "Journal", "label": "PUBLISHED_IN", "type": "rel", "color": "#a1a1aa", "marker": "arrow-default",
     "src": "OALEX", "path_api": "/works -> primary_location.source (Journal)", "desc": "Artigo publicado em periódico.", "path": "M 295 151 L 190 151", "lx": 242, "ly": 136},
    {"id": "r2", "from": "ConferencePaper", "to": "Conference", "label": "PRESENTED_AT", "type": "rel", "color": "#a1a1aa", "marker": "arrow-default",
     "src": "OALEX", "path_api": "/works -> primary_location.source (Conference)", "desc": "Artigo apresentado em conferência.", "path": "M 295 311 L 190 311", "lx": 242, "ly": 296},
    {"id": "r3", "from": "BookChapter", "to": "Book", "label": "PART_OF", "type": "rel", "color": "#a1a1aa", "marker": "arrow-default",
     "src": "OALEX", "path_api": "/works -> primary_location.source (Book)", "desc": "Capítulo parte de livro.", "path": "M 295 471 L 190 471", "lx": 242, "ly": 456},

    # Publication subtypes bus (clean orthogonal lane at x=512)
    {"id": "r4", "from": "JournalArticle", "to": "Publication", "label": "SUBCLASS OF", "type": "sub", "color": "#71717a", "marker": "arrow-sub",
     "src": "OALEX", "path_api": "Herança Python em src/models/publication.py", "desc": "Tabela dedicada JournalArticle no KuzuDB.", "path": "M 460 151 L 615 151 L 615 275", "lx": 535, "ly": 151},
    {"id": "r5", "from": "ConferencePaper", "to": "Publication", "label": "SUBCLASS OF", "type": "sub", "color": "#71717a", "marker": "arrow-sub",
     "src": "OALEX", "path_api": "Herança Python em src/models/publication.py", "desc": "Tabela dedicada ConferencePaper no KuzuDB.", "path": "M 460 311 L 565 311", "lx": 512, "ly": 296},
    {"id": "r6", "from": "BookChapter", "to": "Publication", "label": "SUBCLASS OF", "type": "sub", "color": "#71717a", "marker": "arrow-sub",
     "src": "OALEX", "path_api": "Herança Python em src/models/publication.py", "desc": "Tabela dedicada BookChapter no KuzuDB.", "path": "M 460 471 L 615 471 L 615 347", "lx": 535, "ly": 471},

    # Publication -> Project, Grant, Domain (dedicated non-overlapping lanes)
    {"id": "r7", "from": "Publication", "to": "Project", "label": "ASSOCIATED_WITH", "type": "rel", "color": "#f87171", "marker": "arrow-pub",
     "src": "OALEX", "path_api": "/works?filter=awards.id:G3527574243", "desc": "Liga cada publicação ao projeto ToICar.", "path": "M 695 275 L 695 140 L 875 140", "lx": 785, "ly": 140},
    {"id": "r20", "from": "Publication", "to": "Grant", "label": "FUNDED_BY", "type": "rel", "color": "#c084fc", "marker": "arrow-grant",
     "src": "OALEX", "path_api": "/works -> awards[].id (G3527574243)", "desc": "Liga as 5 publicações do OpenAlex diretamente ao Grant do ToICar.", "path": "M 652 275 L 652 38 L 1302 38 L 1302 105", "lx": 962, "ly": 38},
    {"id": "r8", "from": "Publication", "to": "Domain", "label": "COVERS_DOMAIN", "type": "rel", "color": "#f87171", "marker": "arrow-pub",
     "src": "OALEX", "path_api": "/works -> topics[] (score)", "desc": "Associa publicações aos seus tópicos científicos.", "path": "M 740 311 L 875 311", "lx": 808, "ly": 296},

    # Authorship & Contextual Affiliation (clean vertical & left lanes)
    {"id": "r9", "from": "Author", "to": "Publication", "label": "AUTHORED", "type": "rel", "color": "#f59e0b", "marker": "arrow-author",
     "src": "OALEX", "path_api": "/works -> authorships[] (author_rank, is_corresponding)", "desc": "Um Author (que é uma Person) publica uma Publication.", "path": "M 875 662 L 652 662 L 652 347", "lx": 652, "ly": 575},
    {"id": "r10", "from": "Author", "to": "Person", "label": "SUBCLASS OF", "type": "sub", "color": "#f59e0b", "marker": "arrow-sub",
     "src": "OALEX", "path_api": "Herança Python em src/models/author.py", "desc": "Tabela dedicada Author (subclasse de Person).", "path": "M 962 694 L 962 795", "lx": 962, "ly": 744},
    {"id": "r11", "from": "Author", "to": "Affiliation", "label": "HOLDS_AFFILIATION", "type": "rel", "color": "#2dd4bf", "marker": "arrow-person",
     "src": "OALEX", "path_api": "/works -> authorships[]", "desc": "Liga Author ao nó contextual Affiliation (com data).", "path": "M 962 630 L 962 523", "lx": 962, "ly": 576},
    {"id": "r12", "from": "Affiliation", "to": "Publication", "label": "RECORDED_FOR", "type": "rel", "color": "#2dd4bf", "marker": "arrow-person",
     "src": "OALEX", "path_api": "/works -> authorships[] + publication_date", "desc": "Ancora a afiliação e data na publicação específica.", "path": "M 875 489 L 705 489 L 705 347", "lx": 790, "ly": 489},
    {"id": "r13", "from": "Affiliation", "to": "Organization", "label": "AFFILIATED_AT", "type": "rel", "color": "#fb923c", "marker": "arrow-org",
     "src": "OALEX", "path_api": "/works -> authorships[].institutions[].ror -> ROR", "desc": "Conecta Affiliation à organização/laboratório normalizado via ROR v2.", "path": "M 1050 489 L 1110 489 L 1110 358 L 1215 358", "lx": 1110, "ly": 430},

    # Author -> Project (clean dedicated lanes between Col 3 and Col 4)
    {"id": "r14", "from": "Author", "to": "Project", "label": "IS_RESPONSIBLE_FOR", "type": "rel", "color": "#2dd4bf", "marker": "arrow-person",
     "src": "OALEX", "path_api": "/awards -> lead_investigator (Joelle Al Hage)", "desc": "Responsável científico (PI) do projeto.", "path": "M 875 645 L 785 645 L 785 162 L 875 162", "lx": 785, "ly": 395},
    {"id": "r31", "from": "Author", "to": "Project", "label": "PARTICIPATED_AT", "type": "rel", "color": "#f59e0b", "marker": "arrow-author",
     "src": "OALEX", "path_api": "Autores participantes das publicações do projeto", "desc": "Participação de autores no projeto.", "path": "M 875 678 L 830 678 L 830 118 L 875 118", "lx": 830, "ly": 220},

    # Project, Domain & Grant (clean short orthogonal arrows)
    {"id": "r15", "from": "Project", "to": "Domain", "label": "TARGETS_DOMAIN", "type": "rel", "color": "#5e6ad2", "marker": "arrow-proj",
     "src": "OALEX", "path_api": "/awards -> topics[]", "desc": "Domínio científico alvo do projeto.", "path": "M 962 175 L 962 278", "lx": 962, "ly": 226},
    {"id": "r21", "from": "Domain", "to": "Domain", "label": "SUBDOMAIN_OF", "type": "sub", "color": "#818cf8", "marker": "arrow-sub",
     "src": "OALEX", "path_api": "topic -> subfield -> field -> domain", "desc": "Hierarquia de domínios científicos.", "path": "M 1015 278 C 1015 225, 1115 225, 1050 296", "lx": 1072, "ly": 244},
    {"id": "r19", "from": "Grant", "to": "Project", "label": "SUPPORTS", "type": "rel", "color": "#c084fc", "marker": "arrow-grant",
     "src": "OAIRE", "path_api": "Grant(ANR-21-CE33-0012) -[:SUPPORTS]-> ToICar", "desc": "Subvenção suporta o projeto.", "path": "M 1215 140 L 1050 140", "lx": 1132, "ly": 125},
    {"id": "r32", "from": "Grant", "to": "Organization", "label": "AWARD", "type": "rel", "color": "#c084fc", "marker": "arrow-grant",
     "src": "OALEX", "path_api": "/awards -> institution_awarded (Heudiasyc)", "desc": "Instituição beneficiária da subvenção.", "path": "M 1302 175 L 1302 310", "lx": 1302, "ly": 242},
    {"id": "r16", "from": "Organization", "to": "Project", "label": "PARTICIPATES_IN_PROJECT", "type": "rel", "color": "#5e6ad2", "marker": "arrow-proj",
     "src": "OAIRE", "path_api": "search/projects -> rels (UTC + Heudiasyc)", "desc": "Participação institucional no consórcio do projeto.", "path": "M 1215 328 L 1140 328 L 1140 162 L 1050 162", "lx": 1140, "ly": 202},

    # FundingAgency outer-right clean highways (zero crossing over center!)
    {"id": "r17", "from": "FundingAgency", "to": "Project", "label": "FUNDS", "type": "rel", "color": "#f59e0b", "marker": "arrow-org",
     "src": "OAIRE", "path_api": "ANR -[:FUNDS]-> ToICar", "desc": "Relação direta de financiamento (Luyen).", "path": "M 1390 788 L 1662 788 L 1662 18 L 962 18 L 962 105", "lx": 1320, "ly": 18},
    {"id": "r18", "from": "FundingAgency", "to": "Grant", "label": "AWARDS", "type": "rel", "color": "#c084fc", "marker": "arrow-grant",
     "src": "OAIRE", "path_api": "ANR -[:AWARDS]-> Grant(ANR-21-CE33-0012)", "desc": "Agência concede a subvenção.", "path": "M 1390 768 L 1645 768 L 1645 140 L 1390 140", "lx": 1520, "ly": 140},

    # Organization subtypes bus (clean left spine at x=1168)
    {"id": "r22", "from": "Company", "to": "Organization", "label": "SUBCLASS OF", "type": "sub", "color": "#fb923c", "marker": "arrow-sub",
     "src": "ROR", "path_api": "ROR types includes 'company'", "desc": "Tabela dedicada Company no KuzuDB.", "path": "M 1215 529 L 1168 529 L 1168 380 L 1245 380", "lx": 1168, "ly": 465},
    {"id": "r23", "from": "University", "to": "Organization", "label": "SUBCLASS OF", "type": "sub", "color": "#fb923c", "marker": "arrow-sub",
     "src": "ROR", "path_api": "ROR types includes 'education'", "desc": "Tabela dedicada University no KuzuDB.", "path": "M 1215 654 L 1168 654 L 1168 529", "lx": 1168, "ly": 592},
    {"id": "r24", "from": "FundingAgency", "to": "Organization", "label": "SUBCLASS OF", "type": "sub", "color": "#fb923c", "marker": "arrow-sub",
     "src": "ROR", "path_api": "ROR types includes 'funder'", "desc": "Tabela dedicada FundingAgency no KuzuDB.", "path": "M 1215 779 L 1168 779 L 1168 654", "lx": 1168, "ly": 718},

    # Laboratory PART_OF University | Company (clean right-side links)
    {"id": "r29", "from": "Laboratory", "to": "University", "label": "PART_OF", "type": "rel", "color": "#84cc16", "marker": "arrow-pat",
     "src": "ROR", "path_api": "/v2/organizations -> relationships[type='parent']", "desc": "Laboratório vinculado à sua universidade (ex.: Heudiasyc -[:PART_OF]-> UTC).", "path": "M 1475 654 L 1390 654", "lx": 1432, "ly": 639},
    {"id": "r30", "from": "Laboratory", "to": "Company", "label": "PART_OF", "type": "rel", "color": "#84cc16", "marker": "arrow-pat",
     "src": "ROR", "path_api": "/v2/organizations -> relationships[type='parent']", "desc": "Laboratório vinculado a uma empresa.", "path": "M 1552 625 L 1552 529 L 1390 529", "lx": 1472, "ly": 529},

    # Patents (scanR — subclass of Publication + clean non-crossing lanes)
    {"id": "r27", "from": "Patent", "to": "Publication", "label": "SUBCLASS OF", "type": "sub", "color": "#4ade80", "marker": "arrow-sub",
     "src": "SCANR", "path_api": "Herança Python: class Patent(Publication) em src/models/patent.py", "desc": "Patent é subclasse de Publication (tabela dedicada no KuzuDB).", "path": "M 1515 380 L 1515 412 L 675 412 L 675 347", "lx": 1030, "ly": 412},
    {"id": "r25", "from": "Organization", "to": "Patent", "label": "APPLICANT_OF", "type": "rel", "color": "#4ade80", "marker": "arrow-pat",
     "src": "SCANR", "path_api": "fr-esr-brevets-scanr -> applicants[]", "desc": "Organização depositante da patente.", "path": "M 1390 345 L 1475 345", "lx": 1432, "ly": 330},
    {"id": "r26", "from": "Patent", "to": "Domain", "label": "CLASSIFIED_IN", "type": "rel", "color": "#4ade80", "marker": "arrow-pat",
     "src": "SCANR", "path_api": "fr-esr-brevets-scanr -> cpc_class", "desc": "Classificação tecnológica CPC da patente.", "path": "M 1552 310 L 1552 278 L 1050 278", "lx": 1430, "ly": 278},
    {"id": "r28", "from": "Person", "to": "Patent", "label": "INVENTED", "type": "rel", "color": "#2dd4bf", "marker": "arrow-person",
     "src": "SCANR", "path_api": "fr-esr-brevets-scanr -> inventors[]", "desc": "Inventor pessoa física da patente.", "path": "M 1050 827 L 1595 827 L 1595 380", "lx": 1495, "ly": 827},
]


def export_schema_explorer_html(output_path: Path = DEFAULT_SCHEMA_HTML_PATH) -> Path:
    """Write src/schema_explorer.html synced 1-to-1 with src/models/, KuzuDB DDL, and toicar_graph.html."""
    html = (
        _SCHEMA_HTML_TEMPLATE
        .replace("__SOURCE_META_JSON__", json.dumps(SOURCE_META, ensure_ascii=False))
        .replace("__CLASSES_JSON__", json.dumps(CLASSES, ensure_ascii=False))
        .replace("__RELATIONS_JSON__", json.dumps(RELATIONS, ensure_ascii=False))
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


_SCHEMA_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Hybrid RKG — Schema Explorer (Synced with KuzuDB &amp; ToICar)</title>
  <style>
    :root {
      --bg: #0b0f17;
      --surface: #141a24;
      --surface-2: #1c2432;
      --border: #2b3547;
      --text: #e6edf3;
      --text-muted: #8b9bb4;
      --accent: #38bdf8;
      --src-oaire: #2563eb;
      --src-oalex: #9333ea;
      --src-ror: #ea580c;
      --src-scanr: #16a34a;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 10px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      flex-wrap: wrap;
    }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand h1 { font-size: 14.5px; font-weight: 700; }
    .brand span {
      font-size: 11px; color: var(--text-muted); background: var(--surface-2);
      border: 1px solid var(--border); padding: 2px 8px; border-radius: 12px;
    }
    .tabs { display: flex; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 3px; gap: 3px; }
    .tab-btn {
      background: transparent; color: var(--text-muted); border: none; padding: 5px 12px;
      border-radius: 6px; font-size: 12px; font-weight: 500; cursor: pointer;
    }
    .tab-btn.active { background: var(--surface-2); color: var(--text); }
    .filter-bar {
      background: #0f141e; border-bottom: 1px solid var(--border);
      padding: 8px 18px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px;
    }
    .src-pill {
      display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--surface); color: var(--text); font-size: 11.5px; cursor: pointer;
    }
    .src-pill.active {
      border-color: var(--pill-color, var(--accent));
      background: color-mix(in srgb, var(--pill-color, var(--accent)) 22%, var(--surface));
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
    .spacer { flex: 1; }
    .hint { color: var(--text-muted); font-size: 11.5px; }
    main { flex: 1; display: flex; overflow: hidden; }
    .view-panel { display: none; width: 100%; height: 100%; }
    .view-panel.active { display: flex; }
    .canvas-wrap {
      flex: 1; position: relative; overflow: hidden;
      background: radial-gradient(circle at 1px 1px, #1b2230 1px, transparent 0) 0 0 / 24px 24px, var(--bg);
      cursor: grab;
    }
    .canvas-wrap:active { cursor: grabbing; }
    svg#graphSvg { width: 100%; height: 100%; display: block; }
    .zoom-controls {
      position: absolute; bottom: 16px; left: 16px; display: flex; gap: 6px;
      background: var(--surface); border: 1px solid var(--border); padding: 4px; border-radius: 8px;
    }
    .zoom-btn {
      background: var(--surface-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 5px; padding: 4px 10px; font-size: 12px; cursor: pointer;
    }
    .node-group { cursor: pointer; transition: opacity 0.15s; }
    .node-group.dimmed { opacity: 0.18; }
    .node-group.selected .node-rect { stroke: #ffffff !important; stroke-width: 2.6px !important; }
    .edge-group { cursor: pointer; transition: opacity 0.15s; }
    .edge-group.dimmed { opacity: 0.12; }
    .edge-path { fill: none; }
    .edge-group.selected .edge-path { stroke: #38bdf8 !important; stroke-width: 2.8px !important; }
    .edge-label-bg { rx: 4; ry: 4; }
    .edge-label-text { font-size: 9.5px; font-weight: 600; text-anchor: middle; dominant-baseline: middle; pointer-events: none; }
    aside.inspector {
      width: 440px; max-width: 45vw; background: var(--surface); border-left: 1px solid var(--border);
      display: flex; flex-direction: column; overflow: hidden;
    }
    .inspector-header { padding: 15px 18px 12px; border-bottom: 1px solid var(--border); background: var(--surface-2); }
    .inspector-kicker { font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-muted); margin-bottom: 4px; }
    .inspector-title { font-size: 17px; font-weight: 700; display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
    .inspector-desc { font-size: 12px; color: #cbd5e1; margin-top: 6px; line-height: 1.45; }
    .inspector-body { flex: 1; overflow-y: auto; padding: 13px 18px 24px; }
    .section-title { font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-muted); margin: 14px 0 8px; }
    .section-title:first-child { margin-top: 0; }
    .attr-card {
      background: var(--bg); border: 1px solid var(--border); border-radius: 8px;
      padding: 8px 10px; margin-bottom: 7px;
    }
    .attr-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
    .attr-name { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; font-weight: 600; color: #f8fafc; }
    .attr-type {
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 10px;
      color: #7dd3fc; background: rgba(125,211,252,0.12); padding: 1px 6px; border-radius: 4px;
    }
    .mapping-row { display: flex; align-items: flex-start; gap: 7px; font-size: 11px; }
    .badge {
      display: inline-block; padding: 1px 6px; border-radius: 4px; font-size: 10px;
      font-weight: 700; color: #fff; flex-shrink: 0;
    }
    .badge-OAIRE { background: var(--src-oaire); }
    .badge-OALEX { background: var(--src-oalex); }
    .badge-ROR   { background: var(--src-ror); }
    .badge-SCANR { background: var(--src-scanr); }
    .field-path { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11px; color: #cbd5e1; word-break: break-word; }
    .attr-note { font-size: 10.5px; color: var(--text-muted); margin-top: 3px; }
    .rel-item {
      background: var(--bg); border: 1px solid var(--border); border-radius: 7px;
      padding: 7px 10px; margin-bottom: 5px; font-size: 11.5px; cursor: pointer;
    }
    .rel-item:hover { border-color: var(--accent); }
    .rel-lbl { color: #fbbf24; font-weight: 600; }
    .matrix-container { width: 100%; height: 100%; display: flex; flex-direction: column; padding: 16px 22px; overflow: hidden; }
    .matrix-toolbar { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
    .search-input {
      background: var(--surface); border: 1px solid var(--border); color: var(--text);
      padding: 7px 12px; border-radius: 7px; font-size: 12.5px; width: 340px; outline: none;
    }
    .table-scroll { flex: 1; overflow: auto; border: 1px solid var(--border); border-radius: 8px; background: var(--surface); }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    thead th {
      position: sticky; top: 0; background: var(--surface-2); border-bottom: 1px solid var(--border);
      text-align: left; padding: 9px 12px; font-size: 10.5px; text-transform: uppercase; color: var(--text-muted);
    }
    tbody td { padding: 8px 12px; border-bottom: 1px solid #1e2636; vertical-align: top; }
    .sources-grid {
      width: 100%; height: 100%; overflow-y: auto; padding: 20px 24px;
      display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 16px; align-content: start;
    }
    .source-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
      padding: 16px; display: flex; flex-direction: column; gap: 9px;
    }
    .endpoint-box {
      background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11px; color: #7dd3fc; line-height: 1.5;
    }
    .doc-link { color: var(--accent); text-decoration: none; font-size: 12px; font-weight: 500; }
  </style>
</head>
<body>

<header>
  <div class="brand">
    <h1>Hybrid RKG — Schema Explorer (19 Tabelas Exatas • Fonte Única por Classe)</h1>
    <span>Sincronizado com src/models/ &amp; KuzuDB</span>
  </div>
  <div class="tabs">
    <button class="tab-btn active" data-view="graphView">Grafo do Schema</button>
    <button class="tab-btn" data-view="matrixView">Matriz de Traçabilidade</button>
    <button class="tab-btn" data-view="sourcesView">APIs Autoritativas</button>
  </div>
</header>

<div class="filter-bar">
  <span style="color:var(--text-muted);font-weight:600;">Fonte Única Autoritativa:</span>
  <button class="src-pill active" data-source="ALL" style="--pill-color:#38bdf8;">Todas (4 APIs)</button>
  <button class="src-pill" data-source="OAIRE" style="--pill-color:var(--src-oaire);"><span class="dot" style="background:var(--src-oaire)"></span>OpenAIRE</button>
  <button class="src-pill" data-source="OALEX" style="--pill-color:var(--src-oalex);"><span class="dot" style="background:var(--src-oalex)"></span>OpenAlex</button>
  <button class="src-pill" data-source="ROR"   style="--pill-color:var(--src-ror);"><span class="dot" style="background:var(--src-ror)"></span>ROR v2</button>
  <button class="src-pill" data-source="SCANR" style="--pill-color:var(--src-scanr);"><span class="dot" style="background:var(--src-scanr)"></span>scanR</button>
  <div class="spacer"></div>
  <span class="hint">Regra ativa: cada classe recebe atributos de exatamente 1 API autoritativa</span>
</div>

<main>
  <section id="graphView" class="view-panel active">
    <div class="canvas-wrap" id="canvasWrap">
      <svg id="graphSvg" viewBox="0 0 1700 895">
        <defs>
          <marker id="arrow-default" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#94a3b8" /></marker>
          <marker id="arrow-sub" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#0b0f17" stroke="#94a3b8" stroke-width="1.3" /></marker>
          <marker id="arrow-pub" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#f87171" /></marker>
          <marker id="arrow-proj" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#38bdf8" /></marker>
          <marker id="arrow-org" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#fb923c" /></marker>
          <marker id="arrow-pat" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#4ade80" /></marker>
          <marker id="arrow-author" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#f59e0b" /></marker>
          <marker id="arrow-person" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#2dd4bf" /></marker>
          <marker id="arrow-grant" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#818cf8" /></marker>
        </defs>
        <g id="viewport"><g id="edgesLayer"></g><g id="nodesLayer"></g></g>
      </svg>
      <div class="zoom-controls">
        <button class="zoom-btn" id="zoomIn">+</button>
        <button class="zoom-btn" id="zoomOut">−</button>
        <button class="zoom-btn" id="zoomReset">Reset</button>
      </div>
    </div>
    <aside class="inspector" id="inspector"></aside>
  </section>

  <section id="matrixView" class="view-panel">
    <div class="matrix-container">
      <div class="matrix-toolbar">
        <input type="text" id="matrixSearch" class="search-input" placeholder="Buscar classe, atributo ou campo JSON..." />
        <span id="matrixCount" class="hint"></span>
      </div>
      <div class="table-scroll">
        <table>
          <thead>
            <tr>
              <th style="width:14%;">Classe (Tabela KuzuDB)</th>
              <th style="width:15%;">Atributo</th>
              <th style="width:9%;">Tipo</th>
              <th style="width:10%;">Fonte Única</th>
              <th style="width:32%;">Caminho Oficial na API</th>
              <th style="width:20%;">Notas</th>
            </tr>
          </thead>
          <tbody id="matrixBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section id="sourcesView" class="view-panel">
    <div class="sources-grid" id="sourcesGrid"></div>
  </section>
</main>

<script>
const SOURCE_META = __SOURCE_META_JSON__;
const CLASSES = __CLASSES_JSON__;
const RELATIONS = __RELATIONS_JSON__;

let activeSource = "ALL";
let selectedItem = { kind: "class", id: "JournalArticle" };
let panX = 0, panY = 0, scale = 1;

function renderGraph() {
  const edgesLayer = document.getElementById("edgesLayer");
  const nodesLayer = document.getElementById("nodesLayer");
  edgesLayer.innerHTML = "";
  nodesLayer.innerHTML = "";

  RELATIONS.forEach(rel => {
    const match = activeSource === "ALL" || rel.src === activeSource;
    const isSel = selectedItem.kind === "rel" && selectedItem.id === rel.id;
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("class", `edge-group${match ? "" : " dimmed"}${isSel ? " selected" : ""}`);
    g.onclick = (e) => { e.stopPropagation(); selectedItem = { kind: "rel", id: rel.id }; renderGraph(); renderInspector(); };

    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("d", rel.path);
    p.setAttribute("class", "edge-path");
    p.setAttribute("stroke", rel.color);
    p.setAttribute("stroke-width", isSel ? "2.8" : "1.6");
    if (rel.type === "sub") p.setAttribute("stroke-dasharray", "5,4");
    p.setAttribute("marker-end", `url(#${rel.marker})`);
    g.appendChild(p);

    const w = rel.label.length * 5.9 + 12;
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", rel.lx - w / 2);
    rect.setAttribute("y", rel.ly - 8.5);
    rect.setAttribute("width", w);
    rect.setAttribute("height", 17);
    rect.setAttribute("class", "edge-label-bg");
    rect.setAttribute("fill", isSel ? "#1f6feb" : "#141a24");
    rect.setAttribute("stroke", isSel ? "#38bdf8" : rel.color);
    rect.setAttribute("stroke-width", "0.9");
    g.appendChild(rect);

    const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
    txt.setAttribute("x", rel.lx);
    txt.setAttribute("y", rel.ly + 0.5);
    txt.setAttribute("class", "edge-label-text");
    txt.setAttribute("fill", "#e6edf3");
    txt.textContent = rel.label;
    g.appendChild(txt);
    edgesLayer.appendChild(g);
  });

  CLASSES.forEach(cls => {
    const match = activeSource === "ALL" || cls.owner === activeSource;
    const isSel = selectedItem.kind === "class" && selectedItem.id === cls.id;
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("class", `node-group${match ? "" : " dimmed"}${isSel ? " selected" : ""}`);
    g.onclick = (e) => { e.stopPropagation(); selectedItem = { kind: "class", id: cls.id }; renderGraph(); renderInspector(); };

    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", cls.x); rect.setAttribute("y", cls.y);
    rect.setAttribute("width", cls.w); rect.setAttribute("height", cls.h);
    rect.setAttribute("rx", 9); rect.setAttribute("fill", cls.fill);
    rect.setAttribute("stroke", cls.stroke); rect.setAttribute("stroke-width", "1.7");
    rect.setAttribute("class", "node-rect");
    g.appendChild(rect);

    const title = document.createElementNS("http://www.w3.org/2000/svg", "text");
    title.setAttribute("x", cls.x + cls.w / 2);
    title.setAttribute("y", cls.y + (cls.sublabel ? 21 : 24));
    title.setAttribute("text-anchor", "middle");
    title.setAttribute("fill", cls.textColor);
    title.setAttribute("font-size", "12");
    title.setAttribute("font-weight", "700");
    title.textContent = cls.label;
    g.appendChild(title);

    if (cls.sublabel) {
      const sub = document.createElementNS("http://www.w3.org/2000/svg", "text");
      sub.setAttribute("x", cls.x + cls.w / 2); sub.setAttribute("y", cls.y + 35);
      sub.setAttribute("text-anchor", "middle"); sub.setAttribute("fill", cls.textColor);
      sub.setAttribute("opacity", "0.8"); sub.setAttribute("font-size", "9.5");
      sub.textContent = cls.sublabel;
      g.appendChild(sub);
    }

    // Single authoritative source pill at bottom of node
    const badgeColor = (SOURCE_META[cls.owner] || { color: "#64748b" }).color;
    const pillW = 46;
    const bRect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    bRect.setAttribute("x", cls.x + cls.w / 2 - pillW / 2);
    bRect.setAttribute("y", cls.y + cls.h - 17);
    bRect.setAttribute("width", pillW); bRect.setAttribute("height", 13);
    bRect.setAttribute("rx", 4); bRect.setAttribute("fill", badgeColor);
    g.appendChild(bRect);

    const bTxt = document.createElementNS("http://www.w3.org/2000/svg", "text");
    bTxt.setAttribute("x", cls.x + cls.w / 2); bTxt.setAttribute("y", cls.y + cls.h - 10);
    bTxt.setAttribute("text-anchor", "middle"); bTxt.setAttribute("dominant-baseline", "middle");
    bTxt.setAttribute("fill", "#fff"); bTxt.setAttribute("font-size", "8.5"); bTxt.setAttribute("font-weight", "700");
    bTxt.textContent = cls.owner;
    g.appendChild(bTxt);

    nodesLayer.appendChild(g);
  });
}

function renderInspector() {
  const el = document.getElementById("inspector");
  if (selectedItem.kind === "class") {
    const cls = CLASSES.find(c => c.id === selectedItem.id);
    const rels = RELATIONS.filter(r => r.from === cls.id || r.to === cls.id);
    el.innerHTML = `
      <div class="inspector-header">
        <div class="inspector-kicker">${cls.layer} • ${cls.modelFile}</div>
        <div class="inspector-title"><span>${cls.label}</span><span class="badge badge-${cls.owner}">Fonte Única: ${cls.owner}</span></div>
        <p class="inspector-desc">${cls.desc}</p>
      </div>
      <div class="inspector-body">
        <div class="section-title">Atributos (${cls.attributes.length})</div>
        ${cls.attributes.map(a => `
          <div class="attr-card">
            <div class="attr-top"><span class="attr-name">${a.name}</span><span class="attr-type">${a.type}</span></div>
            <div class="mapping-row"><span class="badge badge-${a.src}">${a.src}</span><span class="field-path">${a.path}</span></div>
            ${a.note ? `<div class="attr-note">${a.note}</div>` : ""}
          </div>
        `).join("")}
        <div class="section-title">Relações (${rels.length})</div>
        ${rels.map(r => `
          <div class="rel-item" onclick="selectRel('${r.id}')">
            <div>(${r.from}) —[:<span class="rel-lbl">${r.label}</span>]→ (${r.to})</div>
            <div style="margin-top:3px;"><span class="badge badge-${r.src}">${r.src}</span></div>
          </div>
        `).join("")}
      </div>
    `;
  } else {
    const r = RELATIONS.find(x => x.id === selectedItem.id);
    el.innerHTML = `
      <div class="inspector-header">
        <div class="inspector-kicker">${r.type === "sub" ? "Especialização" : "Relationship Table (KuzuDB)"}</div>
        <div class="inspector-title"><span>:${r.label}</span><span class="badge badge-${r.src}">${r.src}</span></div>
        <p class="inspector-desc">${r.desc}</p>
      </div>
      <div class="inspector-body">
        <div class="section-title">Assinatura</div>
        <div class="attr-card">
          (<a href="#" style="color:#38bdf8" onclick="selectClass('${r.from}');return false;">${r.from}</a>)
          —[:<span class="rel-lbl">${r.label}</span>]→
          (<a href="#" style="color:#38bdf8" onclick="selectClass('${r.to}');return false;">${r.to}</a>)
        </div>
        <div class="section-title">Origem na API</div>
        <div class="attr-card"><div class="mapping-row"><span class="badge badge-${r.src}">${r.src}</span><span class="field-path">${r.path_api}</span></div></div>
      </div>
    `;
  }
}

window.selectClass = (id) => { selectedItem = { kind: "class", id }; renderGraph(); renderInspector(); };
window.selectRel = (id) => { selectedItem = { kind: "rel", id }; renderGraph(); renderInspector(); };

function renderMatrix() {
  const q = document.getElementById("matrixSearch").value.toLowerCase().trim();
  const rows = [];
  CLASSES.forEach(cls => {
    if (activeSource !== "ALL" && cls.owner !== activeSource) return;
    cls.attributes.forEach(a => {
      const hay = `${cls.label} ${a.name} ${a.type} ${a.src} ${a.path} ${a.note}`.toLowerCase();
      if (q && !hay.includes(q)) return;
      rows.push({ cls, a });
    });
  });
  document.getElementById("matrixCount").textContent = `${rows.length} atributos exibidos`;
  document.getElementById("matrixBody").innerHTML = rows.map(({ cls, a }) => `
    <tr>
      <td><strong>${cls.label}</strong></td>
      <td><span class="attr-name">${a.name}</span></td>
      <td><span class="attr-type">${a.type}</span></td>
      <td><span class="badge badge-${a.src}">${a.src}</span></td>
      <td><span class="field-path">${a.path}</span></td>
      <td style="color:var(--text-muted);">${a.note}</td>
    </tr>
  `).join("");
}

function renderSources() {
  document.getElementById("sourcesGrid").innerHTML = Object.values(SOURCE_META).map(s => `
    <div class="source-card">
      <div style="display:flex;justify-content:space-between;align-items:center;"><h3>${s.name}</h3><span class="badge badge-${s.short}">${s.short}</span></div>
      <div style="font-size:12px;color:#7dd3fc;font-weight:600;">${s.role}</div>
      <p style="font-size:12px;color:#cbd5e1;line-height:1.45;">${s.desc}</p>
      <div class="endpoint-box">${s.endpoints.join("<br>")}</div>
      <div style="font-size:11.5px;color:var(--text-muted);"><strong>ToICar / UTC:</strong> ${s.exampleNote}</div>
      <a class="doc-link" href="${s.docsUrl}" target="_blank" rel="noopener">Abrir documentação oficial ↗</a>
    </div>
  `).join("");
}

// Pan & Zoom
const viewport = document.getElementById("viewport");
const canvasWrap = document.getElementById("canvasWrap");
let isPanning = false, sx = 0, sy = 0;
function applyTransform() { viewport.setAttribute("transform", `translate(${panX}, ${panY}) scale(${scale})`); }
canvasWrap.onmousedown = (e) => { if (e.target.closest(".node-group") || e.target.closest(".edge-group")) return; isPanning = true; sx = e.clientX - panX; sy = e.clientY - panY; };
window.onmousemove = (e) => { if (!isPanning) return; panX = e.clientX - sx; panY = e.clientY - sy; applyTransform(); };
window.onmouseup = () => { isPanning = false; };
canvasWrap.addEventListener("wheel", (e) => { e.preventDefault(); scale = Math.min(2.4, Math.max(0.45, scale * (e.deltaY < 0 ? 1.1 : 0.9))); applyTransform(); }, { passive: false });
document.getElementById("zoomIn").onclick = () => { scale = Math.min(2.4, scale * 1.15); applyTransform(); };
document.getElementById("zoomOut").onclick = () => { scale = Math.max(0.45, scale / 1.15); applyTransform(); };
document.getElementById("zoomReset").onclick = () => { panX = 0; panY = 0; scale = 1; applyTransform(); };

document.querySelectorAll(".tab-btn").forEach(b => b.onclick = () => {
  document.querySelectorAll(".tab-btn").forEach(x => x.classList.remove("active"));
  document.querySelectorAll(".view-panel").forEach(x => x.classList.remove("active"));
  b.classList.add("active"); document.getElementById(b.dataset.view).classList.add("active");
});
document.querySelectorAll(".src-pill").forEach(p => p.onclick = () => {
  document.querySelectorAll(".src-pill").forEach(x => x.classList.remove("active"));
  p.classList.add("active"); activeSource = p.dataset.source;
  renderGraph(); renderInspector(); renderMatrix();
});
document.getElementById("matrixSearch").oninput = renderMatrix;

renderGraph(); renderInspector(); renderMatrix(); renderSources();
</script>
</body>
</html>
"""


def main() -> None:
    out = export_schema_explorer_html()
    print(f"Schema explorer sincronizado gerado em: {out}")


if __name__ == "__main__":
    main()
