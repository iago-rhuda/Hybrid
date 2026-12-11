"""Canonical entity-resolution & normalization helpers to prevent duplicates and homonym collisions at scale."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_ORDINAL_PREFIX_RE = re.compile(r"^\s*\d+(?:st|nd|rd|th|ème|eme|er|e)\s+", re.IGNORECASE)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$", re.IGNORECASE)

ANR_ROR_ID = "https://ror.org/00rbzpz17"
EU_COMMISSION_ROR_ID = "https://ror.org/00k4n6c32"
CNRS_ROR_ID = "https://ror.org/02feahw73"

PUBLICATION_PRECEDENCE: dict[str, int] = {
    "JournalArticle": 4,
    "ConferencePaper": 4,
    "BookChapter": 4,
    "Patent": 4,
    "Publication": 1,
}


def short_hash(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:16]


def normalize_text(text: str) -> str:
    """Strip diacritics, normalize ligatures, lowercase, and collapse whitespace."""
    nfkd = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    cleaned = stripped.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae").replace("Æ", "ae")
    return " ".join(cleaned.lower().split())


def normalize_doi(raw: str) -> str:
    """Canonical lowercase DOI without URL/prefix noise."""
    val = str(raw or "").strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if val.lower().startswith(prefix):
            val = val[len(prefix) :]
    return val.strip().lower()


def normalize_orcid(raw: str) -> str:
    """Canonical ORCID ID (0000-0000-0000-000X) or empty string if invalid."""
    val = str(raw or "").strip()
    for prefix in ("https://orcid.org/", "http://orcid.org/"):
        if val.lower().startswith(prefix):
            val = val[len(prefix) :]
    val = val.strip("/").upper()
    return val if _ORCID_RE.match(val) else ""


def normalize_project_ref(raw: str) -> str:
    """Normalize project funding reference (e.g., 'anr 21 ce33 0012' -> 'ANR-21-CE33-0012')."""
    s = " ".join(str(raw or "").strip().upper().split())
    if s.startswith("ANR ") or s.startswith("ANR-"):
        s = re.sub(r"\s+", "-", s)
    return s


def normalize_conference_key(title: str, year: str | int = "") -> str:
    """Normalize conference titles (strip ordinal prefixes & punctuation) to merge duplicates."""
    base = normalize_text(title)
    base = _ORDINAL_PREFIX_RE.sub("", base)
    # Remove trailing/leading year tokens if already appended separately
    yr = str(year or "")[:4]
    if yr.isdigit():
        base = re.sub(rf"\b{yr}\b", " ", base)
    alnum = _NON_ALNUM_RE.sub(" ", base).strip()
    key = f"{alnum}|{yr}" if yr.isdigit() else alnum
    return f"conference:{short_hash(key or 'unknown')}"


def normalize_title_year_key(title: str, year: int | str = 0) -> str:
    """Secondary publication deduplication key (normalized title + publication year)."""
    alnum = _NON_ALNUM_RE.sub(" ", normalize_text(title)).strip()
    if not alnum:
        return ""
    yr = str(year or "")[:4]
    return f"{alnum}|{yr}"


def canonical_author_id(
    full_name: str,
    *,
    id_hal: str = "",
    orcid: str = "",
    person_id: str | int = "",
    struct_scope: str = "",
) -> str:
    """Deterministic Author/Person ID using persistent-ID hierarchy to avoid duplicates & homonym collisions.

    Priority:
      1. Canonical ORCID (`author:orcid:...`)
      2. Canonical HAL idHal (`author:idhal:...`)
      3. HAL numeric person ID (`author:halp:...`)
      4. Fallback: normalized name scoped by primary structure ID when available (`author:name:...`)
    """
    norm_orcid = normalize_orcid(orcid)
    if norm_orcid:
        return f"author:orcid:{norm_orcid}"
    clean_idhal = str(id_hal or "").strip().lower()
    if clean_idhal:
        return f"author:idhal:{clean_idhal}"
    clean_pid = str(person_id or "").strip()
    if clean_pid and clean_pid != "0":
        return f"author:halp:{clean_pid}"
    norm_name = normalize_text(full_name)
    scope = str(struct_scope or "").strip()
    key = f"{norm_name}@{scope}" if scope else norm_name
    return f"author:name:{short_hash(key or 'unknown')}"


def infer_funder_ror(project_ref: str, funding_source: str = "") -> tuple[str, str]:
    """Infer authoritative (funder_name, funder_ror_url) dynamically from project reference / source."""
    ref = normalize_project_ref(project_ref)
    src = (funding_source or "").upper()
    if ref.startswith("ANR-") or "ANR" in src:
        return "ANR", ANR_ROR_ID
    if any(tok in ref for tok in ("H2020", "HORIZON", "ERC", "FP7", "HE-")) or any(
        tok in src for tok in ("EC", "HORIZON", "ERC", "EUROPEAN")
    ):
        return "European Commission", EU_COMMISSION_ROR_ID
    if "CNRS" in src or ref.startswith("CNRS-"):
        return "CNRS", CNRS_ROR_ID
    return funding_source or "UNKNOWN", ""
