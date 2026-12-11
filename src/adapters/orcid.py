"""ORCID Public API v3.0 adapter — Authoritative identity & employment verification for Person / Author."""

from __future__ import annotations

import unicodedata
from typing import Any

import httpx

from src.adapters.base import BaseSourceAdapter
from src.config import ORCID_API_BASE
from src.models import Author, GraphBundle
from src.models.identity import normalize_orcid, normalize_text


def _norm_person(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", name or "")
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return " ".join(stripped.replace("œ", "oe").replace("Œ", "oe").lower().split())


def _normalize_orcid(raw: str) -> str:
    val = str(raw or "").strip()
    for prefix in ("https://orcid.org/", "http://orcid.org/"):
        if val.startswith(prefix):
            val = val[len(prefix) :]
    return val.strip("/")


class ORCIDAdapter(BaseSourceAdapter):
    """Fetches verified researcher identity (/person) and employments (/employments) from ORCID Public API v3.0.

    Single-source rule:
    - Enriches verified Person / Author records with canonical `orcid_id` and marks their authoritative source as `ORCID`.
    - Extracts any ROR disambiguated organization IDs from `/employments` and delegates org metadata to `RORAdapter`.
    """

    source_code = "ORCID"

    def fetch(
        self,
        orcid_ids: list[str],
        *,
        force_refresh: bool = False,
    ) -> dict[str, dict[str, Any]]:
        cache_name = "orcid_records.json"
        cached: dict[str, dict[str, Any]] = {} if force_refresh else (self.read_cache(cache_name) or {})

        requested = sorted({normalize_orcid(o) for o in orcid_ids if normalize_orcid(o)})
        missing = [oid for oid in requested if oid not in cached]
        if missing:
            retrieved_at = self.utc_now_iso()
            headers = {"Accept": "application/json"}
            new_since_flush = 0
            with self._http_client() as client:
                for oid in missing:
                    rec: dict[str, Any] = {"orcid": oid, "_retrievedAt": retrieved_at, "person": {}, "employments": []}
                    try:
                        rp = self.request_with_retry(client, "GET", f"{ORCID_API_BASE}/{oid}/person", headers=headers)
                        if rp.status_code == 200:
                            rec["person"] = rp.json()
                        re_ = self.request_with_retry(client, "GET", f"{ORCID_API_BASE}/{oid}/employments", headers=headers)
                        if re_.status_code == 200:
                            groups = re_.json().get("affiliation-group") or []
                            emps: list[dict[str, Any]] = []
                            for g in groups:
                                for s in g.get("summaries") or []:
                                    emp = s.get("employment-summary") or {}
                                    if emp:
                                        emps.append(emp)
                            rec["employments"] = emps
                        if rec["person"]:
                            cached[oid] = rec
                            new_since_flush += 1
                            if new_since_flush >= 20:
                                self.write_cache(cache_name, cached)
                                new_since_flush = 0
                    except httpx.HTTPError:
                        continue
            self.write_cache(cache_name, cached)

        return {oid: cached[oid] for oid in requested if oid in cached}

    def to_graph_bundle(self, raw_data: dict[str, dict[str, Any]], **kwargs: Any) -> GraphBundle:
        bundle = GraphBundle()
        bundle.metrics["orcid_profiles"] = len(raw_data)
        return bundle

    def enrich_bundle(self, target_bundle: GraphBundle, *, force_refresh: bool = False) -> GraphBundle:
        """Verify queued ORCIDs against ORCID Public API v3.0 and attach verified `orcid_id` to matching Authors."""
        if not target_bundle.orcid_ids_to_resolve:
            target_bundle.metrics["orcid_profiles"] = 0
            target_bundle.metrics["orcid_matched_authors"] = 0
            return target_bundle

        raw_orcid = self.fetch(sorted(target_bundle.orcid_ids_to_resolve), force_refresh=force_refresh)

        # Build normalized name -> author_id lookup from existing persons in the bundle
        by_norm_name: dict[str, str] = {}
        for aid, person in target_bundle.persons.items():
            full = f"{person.first_name} {person.last_name}".strip()
            by_norm_name[_norm_person(full)] = aid

        matched_count = 0
        for oid, rec in raw_orcid.items():
            name_obj = (rec.get("person") or {}).get("name") or {}
            given = ((name_obj.get("given-names") or {}).get("value") or "").strip()
            family = ((name_obj.get("family-name") or {}).get("value") or "").strip()
            credit = ((name_obj.get("credit-name") or {}).get("value") or "").strip()

            candidates = [_norm_person(f"{given} {family}"), _norm_person(credit)]
            author_id = next((by_norm_name[c] for c in candidates if c and c in by_norm_name), None)
            if not author_id:
                continue

            existing = target_bundle.persons[author_id]
            emp_orgs = [
                ((emp.get("organization") or {}).get("name") or "").strip()
                for emp in (rec.get("employments") or [])
            ]
            emp_primary = next((n for n in emp_orgs if n), "")

            # Queue any ROR disambiguated organization from ORCID employments
            for emp in rec.get("employments") or []:
                dis = ((emp.get("organization") or {}).get("disambiguated-organization") or {})
                if str(dis.get("disambiguation-source") or "").upper() == "ROR":
                    ror_val = str(dis.get("disambiguated-organization-identifier") or "")
                    if ror_val:
                        target_bundle.ror_ids_to_resolve.add(ror_val)

            target_bundle.persons[author_id] = Author(
                id=existing.id,
                first_name=existing.first_name or given,
                last_name=existing.last_name or family,
                id_hal=existing.id_hal,
                orcid_id=oid,
                primary_affiliation=existing.primary_affiliation or emp_primary,
                is_utc_primary=existing.is_utc_primary,
                source=self.source_code,
            )
            matched_count += 1

        target_bundle.metrics["orcid_profiles"] = len(raw_orcid)
        target_bundle.metrics["orcid_matched_authors"] = matched_count
        return target_bundle
