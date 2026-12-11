# EdgeWatch — Research Knowledge Graph (UTC / KuzuDB)

**EdgeWatch** is a strongly-typed Research Knowledge Graph (RKG) powered by **KuzuDB** and built around **HAL Open Science** as the base model, integrating **ORCID v3.0**, **OpenAlex**, **OpenAIRE**, **ROR API v2**, and **scanR** under a strict **single-authoritative-source per class** rule.

It ships with an interactive local web app (**3D WebGL Graph**, **Official Schema**, **Real Instances**, and a live **Cypher Console**) plus publication-ready **English SVG** and **offline lightweight HTML** exports.

---

## Authoritative Data Sources

| API | Role in EdgeWatch |
|---|---|
| **HAL Open Science** | Base model for `ResearchProduct` / `Publication` subclasses (`JournalArticle`, `ConferencePaper`, `BookChapter`, `Patent`), containers (`Journal`, `Conference`, `Book`), per-author temporal affiliations (`authIdHasStructure_fs`), and the official **HAL Domain Hierarchy** (`domain_s`: level 0 ← level 1). |
| **ORCID Public API v3.0** | Authoritative researcher identity verification (`/v3.0/{orcid}/person`) and employments (`/employments`) for `Person / Author`. |
| **OpenAlex** | Authoritative `Call for Project` (`CallForProject`: award ID, scheme, funding amount, dates), `lead_investigator` (`role = leader | member`), and awarded organizations. |
| **OpenAIRE** | Authoritative `Project` metadata (`search/projects?grantID=...`) and consortium links. |
| **ROR API v2** | Sole authoritative source for `Organization`, `University`, `Laboratory`, `Company`, and `FundingAgency` (including `Laboratory -[:associatedWith]-> Organization`). |

## Included Case Studies (UTC / Heudiasyc)

| Project | ANR Reference | OpenAlex Award | Funding | Coordinator (`leader`) | HAL Publications |
|---|---|---|---:|---|---:|
| **ToICar** | `ANR-21-CE33-0012` | `G3527574243` | 304,640 EUR | Joelle Al Hage | 5 |
| **PRETIV** | `ANR-11-IS03-0001` | `G6577002796` | 207,737 EUR | Franck Davoine | 6 |
| **TAURUS** | `ANR-23-MOXE-0003` | `G8444483199` | 449,679 EUR | Bachir BOUKARRI | 6 |

---

## Quickstart (How to Run)

### Prerequisites
- **Python 3.11, 3.12, or 3.13** *(KuzuDB wheels do not yet support Python 3.14+)*
- Internet access only on the first run (or when passing `--refresh`); all API responses are cached in `data/raw/`.

### Option A — Standard Python (`venv` + `requirements.txt`)

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Option B — Using `uv` (Recommended, fastest)

```bash
uv sync --python 3.13 --extra dev
```

---

## Running the Pipeline & Launching EdgeWatch

> **Note:** Prefix commands with `uv run` if using Option B (e.g., `uv run python -m src.pipeline`).

### 1. Build the KuzuDB Graph & All Exports
Fetches/loads data from HAL, ORCID v3.0, OpenAlex, OpenAIRE, and ROR v2, populates `data/kuzu_db/toicar`, and generates the unified web UI, English SVGs, and lightweight offline HTMLs:

```bash
python -m src.pipeline
```

To bypass the local `data/raw/` cache and re-fetch live data from all APIs:

```bash
python -m src.pipeline --refresh
```

### 2. Start the Interactive EdgeWatch Web App + Live Cypher Server

```bash
python -m src.api.server
```

Then open **http://127.0.0.1:8000** in your browser.
- **3D Graph (`◈`)**: orbit, zoom, inspect nodes, click empty background to clear selection, run live Cypher queries (`Ctrl+J`).
- **Official Schema (`⊞`)**: full HAL-first class & relation diagram with per-attribute API provenance badges.
- **Real Instances (`◎`)**: interactive instance cards (`All Linked`, `ToICar`, `PRETIV`, `TAURUS`) + dynamic Cypher filtering.

> **Concurrency note:** KuzuDB uses a single-writer file lock on `data/kuzu_db/toicar`. Stop the local server (`Ctrl+C`) before re-running `python -m src.pipeline`.

### 3. Run Automated Verification Tests

```bash
pytest -v
```

---

## Regenerating Exports Independently

```bash
# Regenerate English vector SVGs (Official Schema + Real Instances)
python -m src.graph.svg_exporter

# Regenerate ultra-lightweight offline English HTMLs (for email sharing)
python -m src.graph.lite_exporter
```

### Generated Shareable Exports (`docs/exports/`)
- `docs/exports/official_schema_en.svg` — Official General Schema (English vector SVG)
- `docs/exports/real_instances_toicar_en.svg` — Clean 4-tier ToICar Real Instances SVG
- `docs/exports/real_instances_all_projects_en.svg` — Clean 3-project Portfolio SVG (`ToICar + PRETIV + TAURUS`)
- `docs/exports/edgewatch_toicar_lite.html` — Ultra-lightweight (~60 KB) offline interactive HTML (ToICar + Official Schema)
- `docs/exports/edgewatch_instances_lite.html` — Lightweight (~290 KB) offline interactive HTML (All 3 projects + Official Schema)

---

## Project Structure

```text
├── requirements.txt          # Standard pip dependencies
├── pyproject.toml            # uv / hatchling project config
├── src/
│   ├── config.py             # API endpoints & TARGET_PROJECTS (ToICar, PRETIV, TAURUS)
│   ├── pipeline.py           # End-to-end ETL -> KuzuDB -> UI & exports
│   ├── models/               # Typed single-source DTOs (Publication, Project, CallForProject, Author, Affiliation, Organization, Domain, Patent)
│   ├── adapters/             # Isolated API adapters (hal.py, orcid.py, openalex.py, openaire.py, ror.py, scanr.py)
│   ├── graph/                # KuzuDB schema, bulk CSV loader, queries, 3D visualizer, SVG & lite HTML exporters
│   └── api/server.py         # Local HTTP + live KuzuDB Cypher API server
├── tests/
│   └── test_toicar_graph.py  # End-to-end verification suite
├── data/
│   ├── raw/                  # Cached API JSON responses
│   └── kuzu_db/toicar        # KuzuDB database file
└── docs/
    ├── KUZU_SCHEMA.md        # KuzuDB schema documentation
    └── exports/              # Publication-ready English SVGs & offline lite HTMLs
```
