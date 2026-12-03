# KuzuDB Typed Property Graph Schema (1-to-1 with Graph.png & graph_v2.mmd)

This document specifies the physical KuzuDB schema implementing **every single class from [Graph.png](../Graph.png) and [graph_v2.mmd](../graph_v2.mmd) as its own dedicated `NODE TABLE`** (zero merged tables).

The executable DDL is maintained in [schema.py](../src/graph/schema.py).

---

## Node Tables (19 Exact Diagram Classes)

### Publication Layer
- **`Publication`** — base/unclassified publication
- **`JournalArticle`** — linked via `PUBLISHED_IN` $\rightarrow$ **`Journal`**
- **`ConferencePaper`** — linked via `PRESENTED_AT` $\rightarrow$ **`Conference`**
- **`BookChapter`** — linked via `PART_OF` $\rightarrow$ **`Book`**
- **`Patent`** — intellectual property (subclass of `Publication`, sole authoritative source: scanR)

### Project & Funding Layer
- **`Project`** — research project (e.g., ToICar / `ANR-21-CE33-0012`)
- **`Grant`** — detailed funding award (`reference`, `openalex_award_id`, `amount`, `currency`, `start_date`, `end_date`)

### Organization & Laboratory Layer
- **`Organization`** — general organization
- **`University`** — universities (ROR type `'education'`, e.g., UTC)
- **`Company`** — industrial partners (ROR type `'company'`, includes `siren`)
- **`FundingAgency`** — funding bodies (ROR type `'funder'`, e.g., ANR, CNRS)
- **`Laboratory`** — research laboratories (separate class from `University`, ROR type `'facility'`, e.g., Heudiasyc `-[:PART_OF]->` UTC; includes `rnsr`)

### Person, Author & Affiliation Layer
- **`Person`** — individual in the ecosystem
- **`Author`** — researcher who authors publications / invents patents
- **`Affiliation`** *(PersonOrganization)* — contextual temporal affiliation connecting `Author`/`Person`, `Organization` subtype, and `Publication` subtype with `affiliation_date`

### Domain Layer
- **`Domain`** — scientific/technological domain with `SUBDOMAIN_OF` hierarchy

---

## Relationship Tables (Polymorphic KuzuDB `REL TABLE`s, Zero `HAS` Labels)

- `PUBLISHED_IN`: `(JournalArticle) -> (Journal)`
- `PRESENTED_AT`: `(ConferencePaper) -> (Conference)`
- `PART_OF`: `(BookChapter) -> (Book)` | `(Laboratory) -> (University)` | `(Laboratory) -> (Company)`
- `AUTHORED`: `(Author) -> (Publication | JournalArticle | ConferencePaper | BookChapter)`
- `HOLDS_AFFILIATION`: `(Person | Author) -> (Affiliation)`
- `AFFILIATED_AT`: `(Affiliation) -> (Organization | UniversityLab | Company | FundingAgency)`
- `RECORDED_FOR`: `(Affiliation) -> (Publication | JournalArticle | ConferencePaper | BookChapter)`
- `ASSOCIATED_WITH`: `(Publication | JournalArticle | ConferencePaper | BookChapter) -> (Project)`
- `FUNDED_BY`: `(Publication | JournalArticle | ConferencePaper | BookChapter) -> (Grant)`
- `FUNDS`: `(FundingAgency | Organization) -> (Project)`
- `AWARDS`: `(FundingAgency | Organization) -> (Grant)`
- `SUPPORTS`: `(Grant) -> (Project)`
- `PARTICIPATES_IN_PROJECT`: `(Organization | UniversityLab | Company | FundingAgency) -> (Project)`
- `IS_RESPONSIBLE_FOR`: `(Person | Author) -> (Project)`
- `COVERS_DOMAIN`: `(Publication | JournalArticle | ConferencePaper | BookChapter) -> (Domain)`
- `TARGETS_DOMAIN`: `(Project) -> (Domain)`
- `SUBDOMAIN_OF`: `(Domain) -> (Domain)`
- `APPLICANT_OF`: `(Organization | UniversityLab | Company | FundingAgency) -> (Patent)`
- `INVENTED`: `(Author) -> (Patent)`
- `CLASSIFIED_IN`: `(Patent) -> (Domain)`
