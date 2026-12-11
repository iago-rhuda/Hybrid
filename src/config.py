"""Central configuration for the Hybrid RKG ToICar / UTC pipeline."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
DB_DIR = DATA_DIR / "kuzu_db" / "toicar"

# Reference Case Study: ToICar (UTC) + 2 small UTC/Heudiasyc projects sharing ToICar researchers (PRETIV & TAURUS)
TOICAR_ANR_CODE = "ANR-21-CE33-0012"
TOICAR_OPENALEX_AWARD_ID = "G3527574243"
UTC_ROR_ID = "https://ror.org/04y5kwa70"

TARGET_PROJECTS: list[dict[str, str]] = [
    {
        "acronym": "ToICar",
        "anr_code": "ANR-21-CE33-0012",
        "openalex_award_id": "G3527574243",
    },
    {
        "acronym": "PRETIV",
        "anr_code": "ANR-11-IS03-0001",
        "openalex_award_id": "G6577002796",
    },
    {
        "acronym": "TAURUS",
        "anr_code": "ANR-23-MOXE-0003",
        "openalex_award_id": "G8444483199",
    },
]

# Official API Endpoints
OPENAIRE_GRAPH_BASE = "https://api.openaire.eu/graph"
OPENALEX_API_BASE = "https://api.openalex.org"
ROR_API_V2_BASE = "https://api.ror.org/v2"
ORCID_API_BASE = "https://pub.orcid.org/v3.0"

# Polite User-Agent for academic APIs
USER_AGENT = "HybridRKG-UTC/0.1 (mailto:research@utc.fr)"
HTTP_TIMEOUT = 30.0
