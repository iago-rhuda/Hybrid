"""HAL Open Science API adapter — Base model for Publications, Containers, Authors, Affiliations & HAL Domain Hierarchy."""

from __future__ import annotations

import unicodedata
from typing import Any

from src.adapters.base import BaseSourceAdapter
from src.config import TOICAR_ANR_CODE, UTC_ROR_ID
from src.models import (
    Author,
    AuthorOrganization,
    Book,
    BookChapter,
    Conference,
    ConferencePaper,
    EdgeRecord,
    GraphBundle,
    Journal,
    JournalArticle,
    Publication,
    ResearchDomain,
    affiliation_identifier,
)
from src.models.identity import (
    PUBLICATION_PRECEDENCE,
    canonical_author_id,
    normalize_conference_key,
    normalize_doi,
    normalize_project_ref,
    normalize_text,
    normalize_title_year_key,
)

HAL_SEARCH_URL = "https://api.archives-ouvertes.fr/search/"
HAL_REF_STRUCTURE_URL = "https://api.archives-ouvertes.fr/ref/structure/"

# Official HAL domain taxonomy labels (level 0 & level 1 used in UTC / ToICar)
HAL_DOMAIN_LABELS: dict[str, str] = {
    "spi": "Sciences de l'ingénieur [physics] / Engineering Sciences",
    "spi.auto": "Automatique / Robotique / Automatic Control Engineering",
    "spi.signal": "Traitement du signal et de l'image / Signal & Image Processing",
    "spi.meca": "Mécanique [physics.med-ph] / Mechanics",
    "spi.elec": "Electromagnétisme / Electromagnetism",
    "spi.nrj": "Energie électrique / Electric Power",
    "spi.opti": "Optique / Photonique / Optics",
    "info": "Informatique [cs] / Computer Science",
    "info.info-rb": "Robotique [cs.RO] / Robotics",
    "info.info-ai": "Intelligence artificielle [cs.AI] / Artificial Intelligence",
    "info.info-cv": "Vision par ordinateur [cs.CV] / Computer Vision",
    "info.info-sy": "Systèmes et contrôle [cs.SY] / Systems and Control",
    "info.info-lg": "Apprentissage [cs.LG] / Machine Learning",
    "info.info-ts": "Traitement du signal [eess.SP] / Signal Processing",
    "info.info-ma": "Systèmes multi-agents [cs.MA] / Multiagent Systems",
    "info.info-se": "Génie logiciel [cs.SE] / Software Engineering",
    "info.info-ro": "Recherche opérationnelle [cs.RO] / Operations Research",
    "math": "Mathématiques [math] / Mathematics",
    "phys": "Physique [physics] / Physics",
    "sdv": "Sciences du Vivant [q-bio] / Life Sciences",
    "shs": "Sciences de l'Homme et Société / Humanities & Social Sciences",
    "sdu": "Planète et Univers / Earth & Planetary Sciences",
    "chim": "Chimie / Chemistry",
    "stat": "Statistiques [stat] / Statistics",
}

# Known UTC / UMR ROR mappings for HAL structId_i when HAL structRorId_s is omitted
HAL_STRUCT_ROR_MAP: dict[int, str] = {
    93027: UTC_ROR_ID,                        # Université de Technologie de Compiègne
    389870: "https://ror.org/0075hvk77",      # Heudiasyc UMR 7253
    441569: "https://ror.org/02feahw73",      # CNRS
}

HAL_FIELDS = ",".join(
    [
        "docid",
        "halId_s",
        "uri_s",
        "docType_s",
        "title_s",
        "abstract_s",
        "keyword_s",
        "language_s",
        "producedDate_s",
        "publicationDate_s",
        "publicationDateY_i",
        "doiId_s",
        "domain_s",
        "domainAllCode_s",
        "journalTitle_s",
        "journalIssn_s",
        "journalEissn_s",
        "journalPublisher_s",
        "conferenceTitle_s",
        "conferenceStartDate_s",
        "conferenceEndDate_s",
        "city_s",
        "country_s",
        "bookTitle_s",
        "isbn_s",
        "publisher_s",
        "authFullName_s",
        "authFirstName_s",
        "authLastName_s",
        "authIdHal_s",
        "authIdPerson_i",
        "authFullNameIdHal_fs",
        "authORCIDIdExt_s",
        "authIdHasStructure_fs",
        "authIdHasPrimaryStructure_fs",
        "structId_i",
        "structName_s",
        "structAcronym_s",
        "structType_s",
        "structRorId_s",
        "anrProjectId_i",
        "anrProjectTitle_s",
        "anrProjectAcronym_s",
        "anrProjectReference_s",
        "anrProjectCallAcronym_s",
        "europeanProjectReference_s",
        "europeanProjectAcronym_s",
        "europeanProjectTitle_s",
    ]
)


def _hal_pub_cls(doc_type: str) -> type[Publication]:
    dt = (doc_type or "").upper()
    if dt == "ART":
        return JournalArticle
    if dt == "COMM":
        return ConferencePaper
    if dt == "COUV":
        return BookChapter
    return Publication


def _first_str(val: Any) -> str:
    if isinstance(val, list):
        return str(val[0]) if val else ""
    return str(val or "")


def _norm_person(name: str) -> str:
    """Normalize accents & case so 'Joëlle Al Hage' and 'Joelle Al Hage' share one canonical key."""
    nfkd = unicodedata.normalize("NFKD", name or "")
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return " ".join(stripped.replace("œ", "oe").replace("Œ", "oe").lower().split())


def _parse_author_idhal_map(entries: list[str] | None) -> dict[str, str]:
    """Parse HAL `authFullNameIdHal_fs` ('Full Name_FacetSep_idhal') into {norm_name: id_hal}."""
    out: dict[str, str] = {}
    for raw in entries or []:
        parts = str(raw).split("_FacetSep_", 1)
        if len(parts) == 2 and parts[1].strip():
            out[_norm_person(parts[0])] = parts[1].strip().lower()
    return out


def _parse_author_structures(entries: list[str] | None) -> dict[str, list[tuple[int, str]]]:
    """Parse HAL `authIdHasStructure_fs` into {norm_author_name: [(struct_id, struct_name), ...]}."""
    mapping: dict[str, list[tuple[int, str]]] = {}
    for raw in entries or []:
        parts = str(raw).split("_JoinSep_")
        if len(parts) != 2:
            continue
        left, right = parts
        auth_parts = left.split("_FacetSep_", 1)
        struct_parts = right.split("_FacetSep_", 1)
        if len(auth_parts) != 2 or len(struct_parts) != 2:
            continue
        norm_name = _norm_person(auth_parts[1])
        sid_str, sname = struct_parts[0].strip(), struct_parts[1].strip()
        if not sid_str.isdigit():
            continue
        sid = int(sid_str)
        lst = mapping.setdefault(norm_name, [])
        if all(existing_sid != sid for existing_sid, _ in lst):
            lst.append((sid, sname))
    return mapping


def _parse_author_person_ids(entries: list[str] | None) -> dict[str, str]:
    """Extract HAL numeric person ID from `authIdHasStructure_fs` ('<personId>-<formId>_FacetSep_<Name>_JoinSep_...')."""
    out: dict[str, str] = {}
    for raw in entries or []:
        parts = str(raw).split("_JoinSep_")
        if len(parts) != 2:
            continue
        auth_parts = parts[0].split("_FacetSep_", 1)
        if len(auth_parts) != 2:
            continue
        raw_aid, name = auth_parts[0].strip(), auth_parts[1].strip()
        # HAL authId format is '<formId>-<personId>' where personId != 0 when disambiguated
        if "-" in raw_aid:
            pid = raw_aid.split("-", 1)[1].strip()
            if pid.isdigit() and pid != "0":
                out[_norm_person(name)] = pid
    return out


class HALAdapter(BaseSourceAdapter):
    """Fetches HAL Open Science records with cursorMark pagination, retry/backoff, and canonical entity resolution.

    Uses HAL as the base model for Publications, Containers (Journal/Conference/Book),
    Authors (deduplicated via idHal / HAL personId / structure-scoped name),
    Affiliations (per-author via authIdHasStructure_fs + role='leader'|'member'), and HAL Domain Hierarchy.
    """

    source_code = "HAL"

    def _fetch_paginated(
        self,
        query: str,
        *,
        page_size: int = 500,
        max_docs: int | None = None,
    ) -> tuple[int, list[dict[str, Any]], dict[str, str]]:
        """Fetch HAL Solr records using `cursorMark=*` (zero silent truncation) + batch /ref/structure ROR map."""
        docs: list[dict[str, Any]] = []
        num_found = 0
        cursor_mark = "*"

        with self._http_client() as client:
            while True:
                rows = min(page_size, max_docs - len(docs)) if max_docs is not None else page_size
                if rows <= 0:
                    break
                resp = self.request_with_retry(
                    client,
                    "GET",
                    HAL_SEARCH_URL,
                    params={
                        "q": query,
                        "fl": HAL_FIELDS,
                        "rows": rows,
                        "sort": "docid asc",
                        "cursorMark": cursor_mark,
                        "wt": "json",
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
                response_obj = payload.get("response") or {}
                num_found = int(response_obj.get("numFound") or num_found)
                batch = response_obj.get("docs") or []
                if not batch:
                    break
                docs.extend(batch)
                next_cursor = payload.get("nextCursorMark")
                if not next_cursor or next_cursor == cursor_mark or (max_docs is not None and len(docs) >= max_docs):
                    break
                cursor_mark = str(next_cursor)

            # Batch-resolve all HAL structId_i -> official ROR URLs via HAL /ref/structure/
            all_sids: set[int] = set()
            for d in docs:
                for sid in d.get("structId_i") or []:
                    if str(sid).isdigit():
                        all_sids.add(int(sid))
                for raw in d.get("authIdHasStructure_fs") or []:
                    parts = str(raw).split("_JoinSep_")
                    if len(parts) == 2:
                        sid_s = parts[1].split("_FacetSep_", 1)[0].strip()
                        if sid_s.isdigit():
                            all_sids.add(int(sid_s))

            struct_ror_map: dict[str, str] = {str(k): v for k, v in HAL_STRUCT_ROR_MAP.items()}
            sid_list = sorted(all_sids)
            for i in range(0, len(sid_list), 80):
                batch_sids = sid_list[i : i + 80]
                q_str = "docid:(" + " OR ".join(str(x) for x in batch_sids) + ")"
                try:
                    ref_resp = self.request_with_retry(
                        client,
                        "GET",
                        HAL_REF_STRUCTURE_URL,
                        params={"q": q_str, "fl": "docid,ror_s", "rows": 100, "wt": "json"},
                    )
                    if ref_resp.status_code == 200:
                        for sdoc in (ref_resp.json().get("response") or {}).get("docs") or []:
                            did = str(sdoc.get("docid") or "")
                            rors = sdoc.get("ror_s") or []
                            if did and rors:
                                struct_ror_map[did] = str(rors[0])
                except Exception:
                    continue

        return num_found, docs, struct_ror_map

    def fetch(
        self,
        anr_code: str = TOICAR_ANR_CODE,
        *,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        norm_code = normalize_project_ref(anr_code)
        cache_name = f"hal_{norm_code}.json"
        if not force_refresh:
            cached = self.read_cache(cache_name)
            if cached is not None and "structRorMap" in cached and cached.get("hasOrcidField"):
                return cached

        num_found, docs, struct_ror_map = self._fetch_paginated(f'anrProjectReference_s:"{norm_code}"')
        result = {
            "source": self.source_code,
            "retrievedAt": self.utc_now_iso(),
            "queryCode": norm_code,
            "numFound": num_found,
            "docs": docs,
            "structRorMap": struct_ror_map,
            "hasOrcidField": True,
        }
        self.write_cache(cache_name, result)
        return result

    def fetch_utc_all(
        self,
        *,
        max_docs: int | None = None,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        """Mass-ingestion fetch for ALL UTC HAL records (structId_i:93027) using cursorMark pagination."""
        suffix = f"max{max_docs}" if max_docs is not None else "all"
        cache_name = f"hal_utc_{suffix}.json"
        if not force_refresh:
            cached = self.read_cache(cache_name)
            if cached is not None and "structRorMap" in cached and cached.get("hasOrcidField"):
                return cached

        num_found, docs, struct_ror_map = self._fetch_paginated("structId_i:93027", max_docs=max_docs)
        result = {
            "source": self.source_code,
            "retrievedAt": self.utc_now_iso(),
            "queryCode": "UTC_ALL",
            "numFound": num_found,
            "docs": docs,
            "structRorMap": struct_ror_map,
            "hasOrcidField": True,
        }
        self.write_cache(cache_name, result)
        return result

    def to_graph_bundle(
        self,
        raw_data: dict[str, Any],
        *,
        anr_code: str | None = TOICAR_ANR_CODE,
        leader_names: set[str] | None = None,
    ) -> GraphBundle:
        bundle = GraphBundle()
        docs = raw_data.get("docs") or []
        bundle.metrics["hal_pubs"] = len(docs)

        fixed_ref = normalize_project_ref(anr_code) if anr_code else ""
        normalized_leaders = {_norm_person(n) for n in (leader_names or set()) if n}

        struct_ror_map: dict[str, str] = {str(k): v for k, v in HAL_STRUCT_ROR_MAP.items()}
        struct_ror_map.update(raw_data.get("structRorMap") or {})
        utc_code = self.normalize_ror_code(UTC_ROR_ID)

        # In-batch deduplication indexes to prevent duplicates across docs
        pub_by_title_year: dict[str, str] = {}
        journal_by_norm_title: dict[str, str] = {}
        discovered_projects: set[str] = set()

        for doc in docs:
            hal_id = _first_str(doc.get("halId_s"))
            doi = normalize_doi(_first_str(doc.get("doiId_s")))
            title = _first_str(doc.get("title_s"))
            pub_date = _first_str(doc.get("publicationDate_s")) or _first_str(doc.get("producedDate_s"))
            pub_year = int(doc.get("publicationDateY_i") or (pub_date[:4] if len(pub_date) >= 4 and pub_date[:4].isdigit() else 0))
            ty_key = normalize_title_year_key(title, pub_year)

            # Secondary dedup: if DOI is absent but same normalized (title + year) already exists, reuse canonical pub_id
            if doi:
                pub_id = f"pub:doi:{doi}"
            elif ty_key and ty_key in pub_by_title_year:
                pub_id = pub_by_title_year[ty_key]
            else:
                pub_id = f"pub:hal:{hal_id}"
            if ty_key and ty_key not in pub_by_title_year:
                pub_by_title_year[ty_key] = pub_id

            pub_cls = _hal_pub_cls(_first_str(doc.get("docType_s")))
            keywords = doc.get("keyword_s") if isinstance(doc.get("keyword_s"), list) else []

            pub_obj = pub_cls(
                id=pub_id,
                title=title,
                abstract=_first_str(doc.get("abstract_s"))[:1500],
                keywords=[str(k) for k in keywords],
                language=_first_str(doc.get("language_s")),
                publication_date=pub_date,
                publication_year=pub_year,
                doi=doi,
                uri=_first_str(doc.get("uri_s")) or f"https://hal.science/{hal_id}",
                citation_count=0,
                source=self.source_code,
            )
            pub_table = pub_obj.node_table
            # Enforce strict subclass precedence (never overwrite JournalArticle/ConferencePaper with generic Publication)
            if pub_id in bundle.publications:
                cur_prec = PUBLICATION_PRECEDENCE.get(bundle.publications[pub_id].node_table, 0)
                inc_prec = PUBLICATION_PRECEDENCE.get(pub_table, 0)
                if inc_prec < cur_prec:
                    continue
            bundle.publications[pub_id] = pub_obj

            # Determine projects linked to this doc (fixed project or all ANR/EU projects in mass UTC mode)
            doc_proj_refs: list[str] = []
            if fixed_ref:
                doc_proj_refs.append(fixed_ref)
            else:
                for raw_ref in (doc.get("anrProjectReference_s") or []) + (doc.get("europeanProjectReference_s") or []):
                    nref = normalize_project_ref(str(raw_ref))
                    if nref and nref not in doc_proj_refs:
                        doc_proj_refs.append(nref)
                        discovered_projects.add(nref)

            for pref in doc_proj_refs:
                pid_proj = f"project:{pref}"
                cfp_id = f"cfp:{pref}"
                bundle.edges.append(
                    EdgeRecord("HAS_RESEARCH_PRODUCT", "Project", pid_proj, pub_table, pub_id, {"source": self.source_code})
                )
                bundle.edges.append(
                    EdgeRecord("FUNDED_BY", pub_table, pub_id, "CallForProject", cfp_id, {"source": self.source_code})
                )

            # Containers from HAL (Journal / Conference / Book) with scale deduplication
            if pub_table == "JournalArticle" and doc.get("journalTitle_s"):
                j_title = _first_str(doc.get("journalTitle_s"))
                j_issn = _first_str(doc.get("journalIssn_s")).strip().upper()
                j_eissn = _first_str(doc.get("journalEissn_s")).strip().upper()
                norm_jt = normalize_text(j_title)
                if j_issn:
                    j_id = f"journal:issn:{j_issn}"
                elif j_eissn:
                    j_id = f"journal:issn:{j_eissn}"
                elif norm_jt in journal_by_norm_title:
                    j_id = journal_by_norm_title[norm_jt]
                else:
                    j_id = f"journal:{self.slug(norm_jt or j_title)}"
                if norm_jt and norm_jt not in journal_by_norm_title:
                    journal_by_norm_title[norm_jt] = j_id
                bundle.journals[j_id] = Journal(
                    id=j_id,
                    title=j_title,
                    issn=j_issn,
                    eissn=j_eissn,
                    publisher=_first_str(doc.get("journalPublisher_s")),
                    source=self.source_code,
                )
                bundle.edges.append(
                    EdgeRecord("PUBLISHED_IN", "JournalArticle", pub_id, "Journal", j_id, {"source": self.source_code})
                )
            elif pub_table == "ConferencePaper" and doc.get("conferenceTitle_s"):
                c_title = _first_str(doc.get("conferenceTitle_s"))
                c_start = _first_str(doc.get("conferenceStartDate_s"))
                c_id = normalize_conference_key(c_title, c_start or pub_year)
                bundle.conferences[c_id] = Conference(
                    id=c_id,
                    title=c_title,
                    start_date=c_start,
                    end_date=_first_str(doc.get("conferenceEndDate_s")),
                    city=_first_str(doc.get("city_s")),
                    country=_first_str(doc.get("country_s")),
                    source=self.source_code,
                )
                bundle.edges.append(
                    EdgeRecord("PRESENTED_AT", "ConferencePaper", pub_id, "Conference", c_id, {"source": self.source_code})
                )
            elif pub_table == "BookChapter" and doc.get("bookTitle_s"):
                b_title = _first_str(doc.get("bookTitle_s"))
                b_isbn = _first_str(doc.get("isbn_s")).strip().upper()
                b_id = f"book:isbn:{b_isbn}" if b_isbn else f"book:{self.slug(normalize_text(b_title) or b_title)}"
                pubs_list = doc.get("publisher_s") if isinstance(doc.get("publisher_s"), list) else []
                bundle.books[b_id] = Book(
                    id=b_id,
                    title=b_title,
                    isbn=b_isbn,
                    publisher=[str(p) for p in pubs_list],
                    source=self.source_code,
                )
                bundle.edges.append(
                    EdgeRecord("PART_OF", "BookChapter", pub_id, "Book", b_id, {"source": self.source_code})
                )

            # HAL Domain Hierarchy (e.g., 0.spi <- 1.spi.auto, 0.info <- 1.info.info-rb)
            raw_domains = doc.get("domain_s") or []
            seen_codes: list[str] = []
            for d_entry in raw_domains:
                parts = str(d_entry).split(".", 1)
                if len(parts) != 2:
                    continue
                level_num, code = parts[0], parts[1]
                dom_id = f"domain:hal:{code}"
                if dom_id not in bundle.domains:
                    bundle.domains[dom_id] = ResearchDomain(
                        id=dom_id,
                        name=HAL_DOMAIN_LABELS.get(code, code),
                        level=f"level_{level_num}",
                        scheme="HAL",
                        source=self.source_code,
                    )
                seen_codes.append(code)
                if "." in code:
                    parent_code = code.rsplit(".", 1)[0]
                    parent_id = f"domain:hal:{parent_code}"
                    if parent_id not in bundle.domains:
                        bundle.domains[parent_id] = ResearchDomain(
                            id=parent_id,
                            name=HAL_DOMAIN_LABELS.get(parent_code, parent_code),
                            level="level_0",
                            scheme="HAL",
                            source=self.source_code,
                        )
                    bundle.edges.append(
                        EdgeRecord("SUBDOMAIN_OF", "Domain", dom_id, "Domain", parent_id, {"source": self.source_code})
                    )

            leaf_codes = [c for c in set(seen_codes) if "." in c] or list(set(seen_codes))
            for code in leaf_codes:
                dom_id = f"domain:hal:{code}"
                bundle.edges.append(
                    EdgeRecord("COVERS_DOMAIN", pub_table, pub_id, "Domain", dom_id, {"score": 1.0, "source": self.source_code})
                )
                for pref in doc_proj_refs:
                    bundle.edges.append(
                        EdgeRecord("TARGETS_DOMAIN", "Project", f"project:{pref}", "Domain", dom_id, {"source": self.source_code})
                    )

            # Queue HAL ORCIDs for authoritative verification & enrichment by ORCIDAdapter
            for raw_orcid in doc.get("authORCIDIdExt_s") or []:
                if raw_orcid:
                    bundle.orcid_ids_to_resolve.add(str(raw_orcid))

            # Per-author exact affiliations & persistent HAL IDs (zero broadcast, zero homonym collision)
            author_structs = _parse_author_structures(doc.get("authIdHasStructure_fs"))
            author_primary_structs = _parse_author_structures(doc.get("authIdHasPrimaryStructure_fs"))
            author_idhal_map = _parse_author_idhal_map(doc.get("authFullNameIdHal_fs"))
            author_person_ids = _parse_author_person_ids(doc.get("authIdHasStructure_fs"))

            full_names = doc.get("authFullName_s") or []
            first_names = doc.get("authFirstName_s") or []
            last_names = doc.get("authLastName_s") or []

            for idx, full_name in enumerate(full_names):
                fn = first_names[idx] if idx < len(first_names) else full_name.split()[0]
                ln = last_names[idx] if idx < len(last_names) else " ".join(full_name.split()[1:])
                norm_name = _norm_person(full_name)
                id_hal = author_idhal_map.get(norm_name, "")
                hal_pid = author_person_ids.get(norm_name, "")

                my_structs = author_structs.get(norm_name, [])
                my_primary = author_primary_structs.get(norm_name, [])
                primary_sid = str(my_primary[0][0]) if my_primary else (str(my_structs[0][0]) if my_structs else "")

                author_id = canonical_author_id(
                    full_name,
                    id_hal=id_hal,
                    person_id=hal_pid,
                    struct_scope=primary_sid,
                )
                is_leader = norm_name in normalized_leaders
                role = "leader" if is_leader else "member"

                my_ror_ids: list[str] = []
                for sid, _sname in my_structs:
                    ror_val = struct_ror_map.get(str(sid))
                    if ror_val and ror_val not in my_ror_ids:
                        my_ror_ids.append(ror_val)
                        bundle.ror_ids_to_resolve.add(ror_val)

                primary_aff_name = my_primary[0][1] if my_primary else (my_structs[0][1] if my_structs else "")
                is_utc = any(self.normalize_ror_code(r) == utc_code for r in my_ror_ids)

                if author_id not in bundle.persons:
                    bundle.persons[author_id] = Author(
                        id=author_id,
                        first_name=str(fn),
                        last_name=str(ln),
                        id_hal=str(id_hal),
                        primary_affiliation=primary_aff_name,
                        is_utc_primary=is_utc,
                        source=self.source_code,
                    )
                else:
                    ex = bundle.persons[author_id]
                    new_id_hal = ex.id_hal or str(id_hal)
                    new_primary = ex.primary_affiliation or primary_aff_name
                    new_utc = ex.is_utc_primary or is_utc
                    if (new_id_hal != ex.id_hal) or (new_primary != ex.primary_affiliation) or (new_utc != ex.is_utc_primary):
                        bundle.persons[author_id] = Author(
                            id=ex.id,
                            first_name=ex.first_name,
                            last_name=ex.last_name,
                            id_hal=new_id_hal,
                            primary_affiliation=new_primary,
                            is_utc_primary=new_utc,
                            source=ex.source,
                        )

                bundle.edges.append(
                    EdgeRecord(
                        "AUTHORED",
                        "Author",
                        author_id,
                        pub_table,
                        pub_id,
                        {"author_rank": idx + 1, "is_corresponding": idx == 0, "source": self.source_code},
                    )
                )
                for pref in doc_proj_refs:
                    pid_proj = f"project:{pref}"
                    bundle.edges.append(
                        EdgeRecord("PARTICIPATED_AT", "Author", author_id, "Project", pid_proj, {"source": self.source_code})
                    )
                    if is_leader:
                        bundle.edges.append(
                            EdgeRecord("IS_RESPONSIBLE_FOR", "Author", author_id, "Project", pid_proj, {"source": self.source_code})
                        )

                for ror_val in my_ror_ids:
                    org_id = f"org:ror:{self.normalize_ror_code(ror_val)}"
                    aff_id = affiliation_identifier(pub_id, author_id, org_id)
                    bundle.affiliations[aff_id] = AuthorOrganization(
                        id=aff_id,
                        publication_id=pub_id,
                        author_id=author_id,
                        organization_id=org_id,
                        affiliation_date=pub_date,
                        role=role,
                        author_rank=idx + 1,
                        is_corresponding=(idx == 0),
                        source=self.source_code,
                    )
                    bundle.edges.append(
                        EdgeRecord("HOLDS_AFFILIATION", "Author", author_id, "Affiliation", aff_id, {"source": self.source_code})
                    )
                    for pref in doc_proj_refs:
                        bundle.edges.append(
                            EdgeRecord("HAS_PARTICIPANT", "Project", f"project:{pref}", "Affiliation", aff_id, {"source": self.source_code})
                        )
                    bundle.edges.append(
                        EdgeRecord("AFFILIATED_AT", "Affiliation", aff_id, "Organization", org_id, {"source": self.source_code})
                    )
                    bundle.edges.append(
                        EdgeRecord("RECORDED_FOR", "Affiliation", aff_id, pub_table, pub_id, {"source": self.source_code})
                    )

        if discovered_projects:
            bundle.metrics["discovered_projects"] = sorted(discovered_projects)
        return bundle
