"""OpenAlex API adapter (Authoritative source for Publications, Containers, Authors, Affiliations, Domains & Grants)."""

from __future__ import annotations

from typing import Any

import httpx

from src.adapters.base import BaseSourceAdapter
from src.config import OPENALEX_API_BASE, TOICAR_ANR_CODE, TOICAR_OPENALEX_AWARD_ID, UTC_ROR_ID
from src.models import (
    Author,
    AuthorOrganization,
    Book,
    BookChapter,
    CallForProject,
    Conference,
    ConferencePaper,
    EdgeRecord,
    GraphBundle,
    Journal,
    JournalArticle,
    Publication,
    ResearchDomain,
    ResearchProject,
    affiliation_identifier,
)


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """Reconstruct plain-text abstract from OpenAlex abstract_inverted_index."""
    if not inverted_index:
        return ""
    words: dict[int, str] = {}
    for word, positions in inverted_index.items():
        for pos in positions:
            words[pos] = word
    return " ".join(words[i] for i in sorted(words))


def _split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _publication_cls(openalex_type: str | None, source_type: str | None) -> type[Publication]:
    t = (openalex_type or "").lower()
    st = (source_type or "").lower()
    if "proceeding" in t or "conference" in t or st == "conference":
        return ConferencePaper
    if "chapter" in t or "book" in t or st in ("book", "book series", "ebook platform"):
        return BookChapter
    if "article" in t or st == "journal":
        return JournalArticle
    return Publication


class OpenAlexAdapter(BaseSourceAdapter):
    """Fetches Awards and Works from OpenAlex and maps them to canonical models.

    Single-source rule:
    - Authoritative for JournalArticle, ConferencePaper, BookChapter, Journal, Conference, Book,
      Author, AuthorOrganization (with affiliation_date), ResearchDomain, and Grant.
    - Never creates Organization attributes (passes ROR IDs to RORAdapter).
    """

    source_code = "OALEX"

    def fetch(
        self,
        award_id: str = TOICAR_OPENALEX_AWARD_ID,
        *,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        cache_name = f"openalex_{award_id}.json"
        if not force_refresh:
            cached = self.read_cache(cache_name)
            if cached is not None:
                return cached

        result: dict[str, Any] = {
            "source": self.source_code,
            "retrievedAt": self.utc_now_iso(),
            "awardId": award_id,
            "award": None,
            "works": [],
        }

        with self._http_client() as client:
            try:
                award_resp = self.request_with_retry(client, "GET", f"{OPENALEX_API_BASE}/awards/{award_id}")
                if award_resp.status_code == 200:
                    result["award"] = award_resp.json()
            except httpx.HTTPError:
                pass

            works_resp = self.request_with_retry(
                client,
                "GET",
                f"{OPENALEX_API_BASE}/works",
                params={"filter": f"awards.id:{award_id}", "per-page": 50},
            )
            works_resp.raise_for_status()
            payload = works_resp.json()
            result["works"] = payload.get("results") or []
            result["meta"] = payload.get("meta") or {}

        self.write_cache(cache_name, result)
        return result

    def fetch_by_funder_award_id(
        self,
        project_code: str,
        *,
        force_refresh: bool = False,
    ) -> dict[str, Any] | None:
        """Look up an OpenAlex Award by funder_award_id (e.g. ANR-21-CE33-0012 or Horizon grant code)."""
        import re

        safe_code = re.sub(r"[^A-Za-z0-9_.-]+", "_", project_code.strip())
        cache_name = f"openalex_code_{safe_code}.json"
        if not force_refresh:
            cached = self.read_cache(cache_name)
            if cached is not None:
                return cached if cached.get("award") else None

        result: dict[str, Any] = {
            "source": self.source_code,
            "retrievedAt": self.utc_now_iso(),
            "projectCode": project_code,
            "awardId": "",
            "award": None,
            "works": [],
        }

        with self._http_client() as client:
            try:
                resp = self.request_with_retry(
                    client,
                    "GET",
                    f"{OPENALEX_API_BASE}/awards",
                    params={"filter": f"funder_award_id:{project_code}", "per-page": 1},
                )
                if resp.status_code == 200:
                    rows = resp.json().get("results") or []
                    if rows:
                        award = rows[0]
                        raw_id = str(award.get("id") or "")
                        result["awardId"] = raw_id.rsplit("/", 1)[-1] if "/" in raw_id else raw_id
                        result["award"] = award
            except httpx.HTTPError:
                pass

        self.write_cache(cache_name, result)
        return result if result.get("award") else None

    def to_graph_bundle(
        self,
        raw_data: dict[str, Any],
        *,
        anr_code: str = TOICAR_ANR_CODE,
        award_id: str = TOICAR_OPENALEX_AWARD_ID,
        default_acronym: str = "ToICar",
        include_works: bool = True,
    ) -> GraphBundle:
        bundle = GraphBundle()
        award = raw_data.get("award") or {}
        works = raw_data.get("works") or []
        utc_code = self.normalize_ror_code(UTC_ROR_ID)

        bundle.metrics["openalex_pubs"] = len(works)
        lead_inv = award.get("lead_investigator") or {}
        lead_author = lead_inv.get("author") or {}
        lead_full = (
            lead_author.get("display_name")
            or f"{lead_inv.get('given_name', '')} {lead_inv.get('family_name', '')}".strip()
        )
        if lead_full:
            bundle.metrics["lead_investigator"] = lead_full

        project_id = f"project:{anr_code}"
        cfp_id = f"cfp:{anr_code}"

        # Project fallback (used only if OpenAIRE did not provide the project record)
        bundle.projects[project_id] = ResearchProject(
            id=project_id,
            reference=anr_code,
            acronym=default_acronym,
            title=award.get("display_name") or default_acronym,
            funding_source="ANR",
            summary=award.get("description") or "",
            start_date=str(award.get("start_date") or ""),
            end_date=str(award.get("end_date") or ""),
            source=self.source_code,
        )

        # CallForProject (authoritative from OpenAlex Award, including real ANR amount & scheme)
        bundle.call_for_projects[cfp_id] = CallForProject(
            id=cfp_id,
            reference=anr_code,
            openalex_award_id=award_id,
            scheme=str(award.get("funder_scheme") or "ANR"),
            amount=float(award.get("amount") or 0.0),
            currency=str(award.get("currency") or "EUR"),
            start_date=str(award.get("start_date") or ""),
            end_date=str(award.get("end_date") or ""),
            source=self.source_code,
        )

        # CallForProject -> AWARD -> Institution awarded (e.g., Heudiasyc, UTC, CNRS)
        awarded_rors: set[str] = set()
        for inst_aw in award.get("institution_awarded") or []:
            if inst_aw.get("ror"):
                awarded_rors.add(str(inst_aw["ror"]))
        for inst_li in (lead_inv.get("institutions") or []):
            if inst_li.get("ror"):
                awarded_rors.add(str(inst_li["ror"]))
        for aw_ror in sorted(awarded_rors):
            bundle.ror_ids_to_resolve.add(aw_ror)
            aw_org_id = f"org:ror:{self.normalize_ror_code(aw_ror)}"
            bundle.edges.append(
                EdgeRecord("AWARD", "CallForProject", cfp_id, "Organization", aw_org_id, {"source": self.source_code})
            )

        if not include_works:
            return bundle

        # Project -> TARGETS_DOMAIN -> Domain (from OpenAlex Award topics)
        for topic in award.get("topics") or []:
            if not topic or not topic.get("id"):
                continue
            dom_id = f"domain:oalex:topic:{topic['id'].split('/')[-1]}"
            bundle.domains[dom_id] = ResearchDomain(
                id=dom_id,
                name=topic.get("display_name", ""),
                level="topic",
                scheme="OpenAlexTopics",
                source=self.source_code,
            )
            bundle.edges.append(
                EdgeRecord("TARGETS_DOMAIN", "Project", project_id, "Domain", dom_id, {"source": self.source_code})
            )

        # Lead Investigator -> IS_RESPONSIBLE_FOR -> Project (e.g., Joelle Al Hage)
        lead_inv = award.get("lead_investigator") or {}
        lead_author = lead_inv.get("author") or {}
        if lead_author.get("display_name") or lead_inv.get("family_name"):
            lead_orcid = (lead_author.get("orcid") or "").replace("https://orcid.org/", "")
            lead_oalex_id = lead_author.get("id") or ""
            lead_full = lead_author.get("display_name") or f"{lead_inv.get('given_name', '')} {lead_inv.get('family_name', '')}".strip()
            fn, ln = _split_name(lead_full)
            lead_id = (
                f"author:orcid:{lead_orcid}"
                if lead_orcid
                else (f"author:oalex:{lead_oalex_id.split('/')[-1]}" if lead_oalex_id else f"author:{self.slug(lead_full)}")
            )
            bundle.persons[lead_id] = Author(
                id=lead_id,
                first_name=fn,
                last_name=ln,
                orcid_id=lead_orcid,
                primary_affiliation=(lead_inv.get("affiliation") or {}).get("name", ""),
                is_utc_primary=True,
                source=self.source_code,
            )
            bundle.edges.append(
                EdgeRecord("IS_RESPONSIBLE_FOR", "Author", lead_id, "Project", project_id, {"source": self.source_code})
            )

        for work in works:
            oalex_work_id = work.get("id", "")
            doi = (work.get("doi") or "").replace("https://doi.org/", "")
            pub_id = f"pub:doi:{doi}" if doi else f"pub:oalex:{oalex_work_id.split('/')[-1]}"
            pub_date = work.get("publication_date") or str(work.get("publication_year") or "")
            pub_year = int(work.get("publication_year") or 0)
            src_container = (work.get("primary_location") or {}).get("source") or {}
            pub_cls = _publication_cls(work.get("type"), src_container.get("type"))
            keywords = [kw.get("display_name", "") for kw in (work.get("keywords") or []) if kw.get("display_name")]

            pub_obj = pub_cls(
                id=pub_id,
                title=work.get("title") or work.get("display_name") or "",
                abstract=reconstruct_abstract(work.get("abstract_inverted_index"))[:1500],
                keywords=keywords,
                language=work.get("language") or "",
                publication_date=pub_date,
                publication_year=pub_year,
                doi=doi,
                uri=oalex_work_id,
                citation_count=int(work.get("cited_by_count") or 0),
                source=self.source_code,
            )
            pub_table = pub_obj.node_table
            bundle.publications[pub_id] = pub_obj

            bundle.edges.append(
                EdgeRecord("HAS_RESEARCH_PRODUCT", "Project", project_id, pub_table, pub_id, {"source": self.source_code})
            )
            bundle.edges.append(
                EdgeRecord("FUNDED_BY", pub_table, pub_id, "CallForProject", cfp_id, {"source": self.source_code})
            )

            # Exact Container class: Journal / Conference / Book
            if src_container.get("display_name"):
                c_oalex_id = src_container.get("id") or ""
                c_name = src_container["display_name"]
                issns = src_container.get("issn") or []
                if pub_table == "JournalArticle":
                    j_id = f"journal:{c_oalex_id.split('/')[-1]}" if c_oalex_id else f"journal:{self.slug(c_name)}"
                    bundle.journals[j_id] = Journal(
                        id=j_id,
                        title=c_name,
                        issn=src_container.get("issn_l") or (issns[0] if issns else ""),
                        eissn=issns[1] if len(issns) > 1 else "",
                        publisher=src_container.get("host_organization_name") or "",
                        url=c_oalex_id,
                        source=self.source_code,
                    )
                    bundle.edges.append(
                        EdgeRecord("PUBLISHED_IN", "JournalArticle", pub_id, "Journal", j_id, {"source": self.source_code})
                    )
                elif pub_table == "ConferencePaper":
                    cf_id = f"conference:{c_oalex_id.split('/')[-1]}" if c_oalex_id else f"conference:{self.slug(c_name)}"
                    bundle.conferences[cf_id] = Conference(
                        id=cf_id,
                        title=c_name,
                        source=self.source_code,
                    )
                    bundle.edges.append(
                        EdgeRecord("PRESENTED_AT", "ConferencePaper", pub_id, "Conference", cf_id, {"source": self.source_code})
                    )
                elif pub_table == "BookChapter":
                    b_id = f"book:{c_oalex_id.split('/')[-1]}" if c_oalex_id else f"book:{self.slug(c_name)}"
                    pub_org = src_container.get("host_organization_name")
                    bundle.books[b_id] = Book(
                        id=b_id,
                        title=c_name,
                        publisher=[pub_org] if pub_org else [],
                        source=self.source_code,
                    )
                    bundle.edges.append(
                        EdgeRecord("PART_OF", "BookChapter", pub_id, "Book", b_id, {"source": self.source_code})
                    )

            # ResearchDomain hierarchy (Topic -> Subfield -> Field -> Domain)
            for topic in (work.get("topics") or [])[:3]:
                chain = [
                    ("domain", topic.get("domain")),
                    ("field", topic.get("field")),
                    ("subfield", topic.get("subfield")),
                    ("topic", topic),
                ]
                prev_id = None
                leaf_id = None
                for level, node in chain:
                    if not node or not node.get("id"):
                        continue
                    dom_id = f"domain:oalex:{level}:{node['id'].split('/')[-1]}"
                    bundle.domains[dom_id] = ResearchDomain(
                        id=dom_id,
                        name=node.get("display_name", ""),
                        level=level,
                        scheme="OpenAlexTopics",
                        source=self.source_code,
                    )
                    if prev_id:
                        bundle.edges.append(
                            EdgeRecord("SUBDOMAIN_OF", "Domain", dom_id, "Domain", prev_id, {"source": self.source_code})
                        )
                    prev_id = dom_id
                    leaf_id = dom_id
                if leaf_id:
                    bundle.edges.append(
                        EdgeRecord(
                            "COVERS_DOMAIN",
                            pub_table,
                            pub_id,
                            "Domain",
                            leaf_id,
                            {"score": float(topic.get("score") or 0.0), "source": self.source_code},
                        )
                    )

            # Authors + Contextual AuthorOrganization (Affiliation with Date)
            for rank_idx, authorship in enumerate(work.get("authorships") or [], start=1):
                author_obj = authorship.get("author") or {}
                author_oalex_id = author_obj.get("id") or ""
                orcid = (author_obj.get("orcid") or "").replace("https://orcid.org/", "")
                full_name = author_obj.get("display_name") or authorship.get("raw_author_name") or "Unknown"
                first_name, last_name = _split_name(full_name)
                author_id = (
                    f"author:orcid:{orcid}"
                    if orcid
                    else (f"author:oalex:{author_oalex_id.split('/')[-1]}" if author_oalex_id else f"author:{self.slug(full_name)}")
                )
                institutions = authorship.get("institutions") or []
                in_utc = any(
                    self.normalize_ror_code(inst.get("ror") or "") == utc_code
                    for inst in institutions
                    if inst.get("ror")
                )
                primary_aff = institutions[0].get("display_name", "") if institutions else ""
                is_corr = bool(authorship.get("is_corresponding"))

                if author_id not in bundle.persons:
                    bundle.persons[author_id] = Author(
                        id=author_id,
                        first_name=first_name,
                        last_name=last_name,
                        orcid_id=orcid,
                        primary_affiliation=primary_aff,
                        is_utc_primary=in_utc,
                        source=self.source_code,
                    )
                elif in_utc and not bundle.persons[author_id].is_utc_primary:
                    existing = bundle.persons[author_id]
                    bundle.persons[author_id] = Author(
                        id=existing.id,
                        first_name=existing.first_name,
                        last_name=existing.last_name,
                        orcid_id=existing.orcid_id,
                        primary_affiliation=existing.primary_affiliation or primary_aff,
                        is_utc_primary=True,
                        source=self.source_code,
                    )

                bundle.edges.append(
                    EdgeRecord(
                        "AUTHORED",
                        "Author",
                        author_id,
                        pub_table,
                        pub_id,
                        {"author_rank": rank_idx, "is_corresponding": is_corr, "source": self.source_code},
                    )
                )
                bundle.edges.append(
                    EdgeRecord("PARTICIPATED_AT", "Author", author_id, "Project", project_id, {"source": self.source_code})
                )

                for inst in institutions:
                    inst_ror = inst.get("ror") or ""
                    if not inst_ror:
                        continue
                    bundle.ror_ids_to_resolve.add(inst_ror)
                    org_id = f"org:ror:{self.normalize_ror_code(inst_ror)}"

                    aff_id = affiliation_identifier(pub_id, author_id, org_id)
                    bundle.affiliations[aff_id] = AuthorOrganization(
                        id=aff_id,
                        publication_id=pub_id,
                        author_id=author_id,
                        organization_id=org_id,
                        affiliation_date=pub_date,
                        author_rank=rank_idx,
                        is_corresponding=is_corr,
                        source=self.source_code,
                    )
                    bundle.edges.append(
                        EdgeRecord("HOLDS_AFFILIATION", "Author", author_id, "Affiliation", aff_id, {"source": self.source_code})
                    )
                    bundle.edges.append(
                        EdgeRecord("HAS_PARTICIPANT", "Project", project_id, "Affiliation", aff_id, {"source": self.source_code})
                    )
                    bundle.edges.append(
                        EdgeRecord("AFFILIATED_AT", "Affiliation", aff_id, "Organization", org_id, {"source": self.source_code})
                    )
                    bundle.edges.append(
                        EdgeRecord("RECORDED_FOR", "Affiliation", aff_id, pub_table, pub_id, {"source": self.source_code})
                    )

        return bundle
