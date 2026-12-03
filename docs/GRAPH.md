# Typed Graph Specification

This document defines the **Typed Property Graph** model used by the platform, following the reference diagram in [Graph.png](../Graph.png).

> **Note:** This is a strongly-typed property graph model designed for native graph storage (KuzuDB), **not** an OWL/RDF ontology. Conceptual type specializations shown as `SUBCLASS OF` in `Graph.png` are implemented in KuzuDB either as typed node tables or via explicit `type` discriminator properties (see [KUZU_SCHEMA.md](KUZU_SCHEMA.md)).

---

## Core Node Types

### Publication

Represents any scientific or technological output.

Specialized types:

- `JournalArticle`
- `ConferencePaper`
- `BookChapter`
- `Patent`

Associated venue/container node types:

- `Journal`
- `Conference`
- `Book`

---

### Project

Represents a funded or institutional research project.

Examples:

- ANR projects (e.g., ToICar / `ANR-21-CE33-0012`)
- European projects (Horizon 2020, Horizon Europe)
- Industrial/collaborative projects

---

### Domain

Represents a scientific discipline, research area, or technological domain. Supports hierarchical specialization (`Domain -> Domain`).

Examples:

- Artificial Intelligence
- Autonomous Vehicles
- Biotechnology

---

### Organization

Represents an institutional entity.

Specialized types:

- `UniversityLab` (University / Research Laboratory)
- `Company`
- `FundingAgency`

---

### Person

Represents an individual involved in research or project management.

Specialized types:

- `Author`

---

### PersonOrganization

Intermediate node capturing the contextual affiliation between a `Person`, an `Organization`, and a specific `Publication`. This preserves historical/temporal affiliations at the time of publication.

---

### Patent

Represents an intellectual property asset (specialized type of `Publication` in the conceptual diagram, linked to inventors and producing organizations).

---

## Type Specializations (Conceptual Hierarchy)

```text
Publication
 ├── JournalArticle  -[:PUBLISHED_IN]-> (Journal)
 ├── ConferencePaper -[:PRESENTED_AT]-> (Conference)
 ├── BookChapter     -[:PART_OF]->      (Book)
 └── Patent

Organization
 ├── Company
 ├── UniversityLab
 └── FundingAgency

Person
 └── Author

Domain
 └── (Domain)-[:SUBCLASS_OF]->(Domain)
```

---

## Core Relationship Types

### Publication Relations

- `(JournalArticle)-[:PUBLISHED_IN]->(Journal)`
- `(ConferencePaper)-[:PRESENTED_AT]->(Conference)`
- `(BookChapter)-[:PART_OF]->(Book)`
- `(Publication)-[:ASSOCIATED_WITH]->(Project)`
- `(Publication)-[:HAS]->(Domain)`
- `(Publication)-[:HAS]->(Author)`

---

### Project Relations

- `(Project)-[:HAS]->(Domain)`
- `(Project)-[:HAS]->(Organization)`

---

### Organization Relations

- `(Organization)-[:FUNDS]->(Project)`
- `(Organization)-[:HAS]->(Domain)`
- `(Organization)-[:PRODUCED_A]->(Patent)`
- `(Organization)-[:HAS]->(PersonOrganization)`

---

### Person, Author & Affiliation Relations

- `(Person)-[:IS_RESPONSIBLE_FOR]->(Project)`
- `(Person)-[:HAS]->(PersonOrganization)`
- `(PersonOrganization)-[:HAS]->(Publication)`
- `(Author)-[:PARTICIPATED_AT]->(Project)`
- `(Author)-[:INVENTED_A]->(Patent)`

---

### Patent Relations

- `(Patent)-[:HAS]->(Domain)`

---

## Future Extension

A `Grant` node type may be introduced if finer granularity between funding instruments and projects is needed:

- `(FundingAgency)-[:AWARDS]->(Grant)`
- `(Grant)-[:SUPPORTS]->(Project)`
