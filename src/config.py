"""Central configuration for the Hybrid RKG ToICar / UTC pipeline."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
DB_DIR = DATA_DIR / "kuzu_db" / "toicar"

# Reference Case Study: ToICar (UTC)
TOICAR_ANR_CODE = "ANR-21-CE33-0012"
TOICAR_OPENALEX_AWARD_ID = "G3527574243"
UTC_ROR_ID = "https://ror.org/04y5kwa70"

# Official API Endpoints
OPENAIRE_GRAPH_BASE = "https://api.openaire.eu/graph"
OPENALEX_API_BASE = "https://api.openalex.org"
ROR_API_V2_BASE = "https://api.ror.org/v2"

# Polite User-Agent for academic APIs
USER_AGENT = "HybridRKG-UTC/0.1 (mailto:research@utc.fr)"
HTTP_TIMEOUT = 30.0
