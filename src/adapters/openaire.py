"""OpenAIRE Graph API adapter — Authoritative source for ResearchProject & consortium participation."""

from __future__ import annotations

from typing import Any

import httpx

from src.adapters.base import BaseSourceAdapter
from src.config import OPENAIRE_GRAPH_BASE, TOICAR_ANR_CODE, UTC_ROR_ID
from src.models import EdgeRecord, GraphBundle, ResearchProject
from src.models.identity import infer_funder_ror, normalize_project_ref

OPENAIRE_SEARCH_PROJECTS_URL = "https://api.openaire.eu/search/projects"
HEUDIASYC_ROR_ID = "https://ror.org/0075hvk77"
ANR_ROR_ID = "https://ror.org/00rbzpz17"


def _val(obj: Any) -> str:
    if isinstance(obj, dict):
        return str(obj.get("$") or "")
    return str(obj or "")


class OpenAIREAdapter(BaseSourceAdapter):
    """Fetches project metadata, participants, and linked research products from OpenAIRE.

    Single-source rule:
    - Authoritative for ResearchProject (via OpenAIRE search/projects?grantID=...).
    - Delegates Organization/University/Laboratory attributes to RORAdapter via ROR IDs.
    """

    source_code = "OAIRE"

    def fetch(
        self,
        anr_code: str = TOICAR_ANR_CODE,
        *,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        cache_name = f"openaire_{anr_code}.json"
        if not force_refresh:
            cached = self.read_cache(cache_name)
            if cached is not None and cached.get("project"):
                return cached

        result: dict[str, Any] = {
            "source": self.source_code,
            "retrievedAt": self.utc_now_iso(),
            "queryCode": anr_code,
            "project": None,
            "researchProducts": [],
            "participants": [],
        }

        with self._http_client() as client:
            # 1. Official OpenAIRE search/projects endpoint (with retry/backoff)
            try:
                resp = self.request_with_retry(
                    client, "GET", OPENAIRE_SEARCH_PROJECTS_URL, params={"grantID": anr_code, "format": "json"}
                )
                if resp.status_code == 200:
                    payload = resp.json()
                    results = ((payload.get("response") or {}).get("results") or {}).get("result") or []
                    if isinstance(results, dict):
                        results = [results]
                    if results:
                        oaf_proj = results[0].get("metadata", {}).get("oaf:entity", {}).get("oaf:project", {})
                        result["project"] = {
                            "title": _val(oaf_proj.get("title")),
                            "acronym": _val(oaf_proj.get("acronym")),
                            "startDate": _val(oaf_proj.get("startdate")),
                            "endDate": _val(oaf_proj.get("enddate")),
                            "summary": _val(oaf_proj.get("summary")),
                            "code": _val(oaf_proj.get("code")) or anr_code,
                        }
                        rels = (oaf_proj.get("rels") or {}).get("rel") or []
                        if isinstance(rels, dict):
                            rels = [rels]
                        for rel in rels:
                            name = _val(rel.get("legalname"))
                            if name:
                                result["participants"].append(
                                    {
                                        "legalname": name,
                                        "openaireId": _val(rel.get("to")),
                                        "class": (rel.get("to") or {}).get("@class", "") if isinstance(rel.get("to"), dict) else "",
                                    }
                                )
            except httpx.HTTPError:
                pass

            # 2. Check linked research products (confirms Luyen's observation: 0 for ToICar in OpenAIRE)
            for endpoint in (
                f"{OPENAIRE_GRAPH_BASE}/v2/researchProducts",
                f"{OPENAIRE_GRAPH_BASE}/v1/researchProducts",
            ):
                try:
                    resp = client.get(endpoint, params={"relProjectCode": anr_code, "pageSize": 20})
                    if resp.status_code == 200:
                        result["researchProducts"] = resp.json().get("results") or []
                        break
                except httpx.HTTPError:
                    continue

        self.write_cache(cache_name, result)
        return result

    def to_graph_bundle(
        self,
        raw_data: dict[str, Any],
        *,
        anr_code: str = TOICAR_ANR_CODE,
        default_acronym: str = "ToICar",
    ) -> GraphBundle:
        bundle = GraphBundle()
        oaire_proj = raw_data.get("project") or {}
        products = raw_data.get("researchProducts") or []
        bundle.metrics["openaire_project_found"] = bool(oaire_proj)
        bundle.metrics["openaire_pubs"] = len(products)

        norm_code = normalize_project_ref(anr_code)
        project_id = f"project:{norm_code}"
        cfp_id = f"cfp:{norm_code}"
        funder_name, funder_ror = infer_funder_ror(norm_code)

        if oaire_proj:
            bundle.projects[project_id] = ResearchProject(
                id=project_id,
                reference=norm_code,
                acronym=oaire_proj.get("acronym") or default_acronym,
                title=oaire_proj.get("title") or "",
                funding_source=funder_name,
                summary=oaire_proj.get("summary") or "",
                start_date=str(oaire_proj.get("startDate") or ""),
                end_date=str(oaire_proj.get("endDate") or ""),
                source=self.source_code,
            )

        utc_org_id = f"org:ror:{self.normalize_ror_code(UTC_ROR_ID)}"
        heudiasyc_org_id = f"org:ror:{self.normalize_ror_code(HEUDIASYC_ROR_ID)}"
        bundle.ror_ids_to_resolve.update({UTC_ROR_ID, HEUDIASYC_ROR_ID})

        # Dynamic FundingAgency -> Project / CallForProject (supports ANR, European Commission/Horizon, CNRS, etc.)
        if funder_ror:
            bundle.ror_ids_to_resolve.add(funder_ror)
            funder_org_id = f"org:ror:{self.normalize_ror_code(funder_ror)}"
            bundle.edges.append(
                EdgeRecord("FUNDS", "FundingAgency", funder_org_id, "Project", project_id, {"source": self.source_code})
            )
            bundle.edges.append(
                EdgeRecord("AWARDS", "FundingAgency", funder_org_id, "CallForProject", cfp_id, {"source": self.source_code})
            )
        bundle.edges.append(
            EdgeRecord("SUPPORTS", "CallForProject", cfp_id, "Project", project_id, {"source": self.source_code})
        )
        bundle.edges.append(
            EdgeRecord(
                "PARTICIPATES_IN_PROJECT",
                "University",
                utc_org_id,
                "Project",
                project_id,
                {"role": "coordinator", "source": self.source_code},
            )
        )
        # Heudiasyc is explicitly listed in OpenAIRE search/projects rels as hasParticipant
        if any("heuristics" in p.get("legalname", "").lower() for p in raw_data.get("participants") or []):
            bundle.edges.append(
                EdgeRecord(
                    "PARTICIPATES_IN_PROJECT",
                    "Laboratory",
                    heudiasyc_org_id,
                    "Project",
                    project_id,
                    {"role": "partner_lab", "source": self.source_code},
                )
            )

        return bundle
