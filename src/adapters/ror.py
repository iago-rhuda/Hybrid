"""ROR API v2 adapter — SOLE authoritative source for Organization, University, Company, FundingAgency & Laboratory."""

from __future__ import annotations

from typing import Any

import httpx

from src.adapters.base import BaseSourceAdapter
from src.config import ROR_API_V2_BASE
from src.models import Company, EdgeRecord, FundingAgency, GraphBundle, Laboratory, Organization, University


def _extract_display_name(ror_record: dict[str, Any]) -> tuple[str, str]:
    display_name, acronym = "", ""
    for entry in ror_record.get("names") or []:
        types = entry.get("types") or []
        if "ror_display" in types and not display_name:
            display_name = entry.get("value", "")
        if "acronym" in types and not acronym:
            acronym = entry.get("value", "")
    return display_name, acronym


def _extract_location(ror_record: dict[str, Any]) -> tuple[str, str]:
    locations = ror_record.get("locations") or []
    if not locations:
        return "", ""
    details = locations[0].get("geonames_details") or {}
    return details.get("country_code", ""), details.get("name", "")


def _extract_external_id(ror_record: dict[str, Any], ext_type: str) -> str:
    for ext in ror_record.get("external_ids") or []:
        if str(ext.get("type", "")).lower() == ext_type.lower():
            if ext.get("preferred"):
                return str(ext["preferred"])
            all_vals = ext.get("all") or []
            if all_vals:
                return str(all_vals[0])
    return ""


def _organization_cls(types: list[str] | None) -> type[Organization]:
    """Map ROR v2 types strictly to separate diagram classes (University != Laboratory)."""
    lower = {t.lower() for t in (types or [])}
    if "facility" in lower:
        return Laboratory
    if "education" in lower:
        return University
    if "company" in lower:
        return Company
    if "funder" in lower:
        return FundingAgency
    return Organization


class RORAdapter(BaseSourceAdapter):
    """Fetches canonical organization & laboratory metadata from ROR API v2 (Schema 2.1).

    Single-source rule: ROR v2 is the SOLE authoritative source for Organization, University,
    Company, FundingAgency, and Laboratory nodes, plus Laboratory -[:PART_OF]-> University|Company links.
    """

    source_code = "ROR"

    def _load_local_ror_dump(self) -> dict[str, dict[str, Any]]:
        """Optional offline ROR Data Dump (data/raw/ror_dump.json) for instant O(1) resolution at mass scale."""
        dump_path = self.cache_dir / "ror_dump.json"
        if not dump_path.exists():
            return {}
        try:
            raw = self.read_cache("ror_dump.json")
            if isinstance(raw, list):
                return {self.normalize_ror_code(r.get("id", "")): r for r in raw if r.get("id")}
            if isinstance(raw, dict):
                return raw
        except Exception:
            return {}
        return {}

    def fetch(
        self,
        ror_ids: list[str],
        *,
        force_refresh: bool = False,
    ) -> dict[str, dict[str, Any]]:
        cache_name = "ror_organizations.json"
        cached: dict[str, dict[str, Any]] = {} if force_refresh else (self.read_cache(cache_name) or {})

        requested = sorted({self.normalize_ror_code(r) for r in ror_ids if r})
        missing = [code for code in requested if code not in cached]

        # 1. Resolve from offline ROR Data Dump first if available (zero HTTP calls!)
        if missing:
            dump = self._load_local_ror_dump()
            if dump:
                for code in list(missing):
                    if code in dump:
                        cached[code] = dump[code]
                        missing.remove(code)

        # 2. Resolve remaining via ROR API v2 with retry/backoff and incremental cache flush
        if missing:
            retrieved_at = self.utc_now_iso()
            new_since_flush = 0
            with self._http_client() as client:
                for code in missing:
                    try:
                        resp = self.request_with_retry(client, "GET", f"{ROR_API_V2_BASE}/organizations/{code}")
                        if resp.status_code == 200:
                            rec = resp.json()
                            rec["_retrievedAt"] = retrieved_at
                            cached[code] = rec
                            new_since_flush += 1
                            if new_since_flush >= 25:
                                self.write_cache(cache_name, cached)
                                new_since_flush = 0
                    except httpx.HTTPError:
                        continue
            self.write_cache(cache_name, cached)

        # Return ONLY the requested ROR IDs (never leak stale cached organizations into the graph)
        return {code: cached[code] for code in requested if code in cached}

    def to_graph_bundle(self, raw_data: dict[str, dict[str, Any]], **kwargs: Any) -> GraphBundle:
        bundle = GraphBundle()
        bundle.metrics["ror_orgs"] = len(raw_data)

        for code, rec in raw_data.items():
            org_id = f"org:ror:{code}"
            name, acronym = _extract_display_name(rec)
            country, city = _extract_location(rec)
            org_cls = _organization_cls(rec.get("types"))
            bundle.organizations[org_id] = org_cls(
                id=org_id,
                name=name,
                acronym=acronym,
                country=country,
                city=city,
                status=str(rec.get("status") or ""),
                ror=rec.get("id") or f"https://ror.org/{code}",
                isni=_extract_external_id(rec, "isni"),
                wikidata=_extract_external_id(rec, "wikidata"),
                source=self.source_code,
            )

        # Extract Laboratory -[:PART_OF]-> University | Company directly from ROR v2 relationships[]
        for code, rec in raw_data.items():
            org_id = f"org:ror:{code}"
            org_node = bundle.organizations.get(org_id)
            if not isinstance(org_node, Laboratory):
                continue
            for rel in rec.get("relationships") or []:
                if str(rel.get("type", "")).lower() != "parent":
                    continue
                parent_ror = rel.get("id") or ""
                parent_id = f"org:ror:{self.normalize_ror_code(parent_ror)}"
                parent_node = bundle.organizations.get(parent_id)
                if isinstance(parent_node, (University, Company)):
                    bundle.edges.append(
                        EdgeRecord(
                            "PART_OF",
                            "Laboratory",
                            org_id,
                            parent_node.node_table,
                            parent_id,
                            {"source": self.source_code},
                        )
                    )

        return bundle

    def enrich_bundle(self, target_bundle: GraphBundle, *, force_refresh: bool = False) -> GraphBundle:
        """Resolve all queued ROR IDs into authoritative ROR v2 nodes and Laboratory PART_OF edges."""
        raw_ror = self.fetch(sorted(target_bundle.ror_ids_to_resolve), force_refresh=force_refresh)
        ror_bundle = self.to_graph_bundle(raw_ror)

        for org_id, ror_org in ror_bundle.organizations.items():
            target_bundle.organizations[org_id] = ror_org

        seen_edges = {(e.rel_type, e.from_id, e.to_id) for e in target_bundle.edges}
        for edge in ror_bundle.edges:
            sig = (edge.rel_type, edge.from_id, edge.to_id)
            if sig not in seen_edges:
                target_bundle.edges.append(edge)
                seen_edges.add(sig)

        target_bundle.metrics["ror_orgs"] = len(raw_ror)
        return target_bundle
