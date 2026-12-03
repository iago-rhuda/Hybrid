"""scanR (MESR) adapter — SOLE authoritative source for Patent nodes."""

from __future__ import annotations

from typing import Any

import httpx

from src.adapters.base import BaseSourceAdapter
from src.models import EdgeRecord, GraphBundle, Patent, ResearchDomain

SCANR_OPENDATA_BASE = "https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets"


class ScanRAdapter(BaseSourceAdapter):
    """Fetches patent records from scanR / MESR Open Data and maps them to canonical Patent models."""

    source_code = "SCANR"

    def fetch(
        self,
        query: str = "Université de Technologie de Compiègne",
        *,
        limit: int = 20,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        cache_name = f"scanr_patents_{self.slug(query)}.json"
        if not force_refresh:
            cached = self.read_cache(cache_name)
            if cached is not None:
                return cached

        result: dict[str, Any] = {
            "source": self.source_code,
            "retrievedAt": self.utc_now_iso(),
            "query": query,
            "patents": [],
        }

        with self._http_client() as client:
            try:
                resp = client.get(
                    f"{SCANR_OPENDATA_BASE}/fr-esr-brevets-scanr/records",
                    params={"where": f'search(applicants, "{query}")', "limit": limit},
                )
                if resp.status_code == 200:
                    result["patents"] = resp.json().get("results") or []
            except httpx.HTTPError:
                pass

        self.write_cache(cache_name, result)
        return result

    def to_graph_bundle(self, raw_data: dict[str, Any], *, applicant_org_id: str | None = None) -> GraphBundle:
        bundle = GraphBundle()
        patents = raw_data.get("patents") or []
        bundle.metrics["scanr_patents"] = len(patents)

        for item in patents:
            pat_code = str(item.get("id") or item.get("publication_number") or self.slug(str(item)))
            pat_id = f"patent:{pat_code}"
            cpc = str(item.get("cpc_class") or item.get("classifications") or "")
            bundle.patents[pat_id] = Patent(
                id=pat_id,
                patent_id=pat_code,
                title=str(item.get("title") or ""),
                application_date=str(item.get("application_date") or item.get("date") or ""),
                cpc_class=cpc,
                source=self.source_code,
            )
            if applicant_org_id:
                bundle.edges.append(
                    EdgeRecord("APPLICANT_OF", "University", applicant_org_id, "Patent", pat_id, {"source": self.source_code})
                )
            if cpc:
                dom_id = f"domain:cpc:{self.slug(cpc)}"
                bundle.domains[dom_id] = ResearchDomain(
                    id=dom_id, name=cpc, level="cpc", scheme="CPC", source=self.source_code
                )
                bundle.edges.append(
                    EdgeRecord("CLASSIFIED_IN", "Patent", pat_id, "Domain", dom_id, {"source": self.source_code})
                )

        return bundle
