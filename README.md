# Hybrid — Research Knowledge Graph (UTC / ToICar)

Multi-source Research Knowledge Graph integrating **OpenAIRE**, **OpenAlex**, **ROR v2**, and **scanR** in **KuzuDB**.

## Case Study: ToICar (`ANR-21-CE33-0012`)

This repository implements the complete end-to-end validation pipeline for the **ToICar** project (UTC):
- **OpenAIRE Graph API:** primary project & funding backbone (`ANR-21-CE33-0012`).
- **OpenAlex API:** enriches missing project–publication links (`awards.id:G3527574243` — 5 publications), authors, contextual affiliations with dates, venues, citations, and topic hierarchies.
- **ROR API v2:** canonical normalization of organizations (e.g., UTC `https://ror.org/04y5kwa70`, ANR `https://ror.org/00rbzpz17`).
- **KuzuDB:** strongly-typed property graph storage with source provenance on every node and edge.

## Quickstart

```powershell
# 1. Install dependencies (Python 3.13 + KuzuDB via uv)
uv sync --python 3.13 --extra dev

# 2. Run the complete ToICar ETL + KuzuDB build + Cypher report
uv run python -m src.pipeline

# 3. Force live refresh from OpenAIRE, OpenAlex, and ROR v2 APIs
uv run python -m src.pipeline --refresh

# 4. Run automated verification tests
uv run pytest
```

## Documentation & Visualizers

- Interactive Schema & API Traceability Explorer: [docs/schema_explorer.html](docs/schema_explorer.html)
- KuzuDB Schema DDL: [docs/KUZU_SCHEMA.md](docs/KUZU_SCHEMA.md)
- Typed Graph Diagram (Mermaid): [graph_v2.mmd](graph_v2.mmd)
- Master Plan & Research Questions: [docs/PROJECT_MASTER_PLAN.md](docs/PROJECT_MASTER_PLAN.md), [docs/RESEARCH_QUESTIONS.md](docs/RESEARCH_QUESTIONS.md)
