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


class HALAdapter(BaseSourceAdapter):
    """Fetches HAL Open Science records for an ANR project and builds the base GraphBundle.

    Uses HAL as the base model for Publications, Containers (Journal/Conference/Book),
    Authors (with id_hal), Affiliations (with role='leader'|'member' & date), and HAL Domain Hierarchy.
    """

    source_code = "HAL"

    def fetch(
        self,
        anr_code: str = TOICAR_ANR_CODE,
        *,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        cache_name = f"hal_{anr_code}.json"
        if not force_refresh:
            cached = self.read_cache(cache_name)
            if cached is not None and "structRorMap" in cached and cached.get("hasOrcidField"):
                return cached

        with self._http_client() as client:
            resp = client.get(
                HAL_SEARCH_URL,
                params={
                    "q": f'anrProjectReference_s:"{anr_code}"',
                    "fl": HAL_FIELDS,
                    "rows": 500,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            docs = (payload.get("response") or {}).get("docs") or []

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
                batch = sid_list[i : i + 80]
                q_str = "docid:(" + " OR ".join(str(x) for x in batch) + ")"
                try:
                    ref_resp = client.get(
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

        result = {
            "source": self.source_code,
            "retrievedAt": self.utc_now_iso(),
            "queryCode": anr_code,
            "numFound": (payload.get("response") or {}).get("numFound", 0),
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
        anr_code: str = TOICAR_ANR_CODE,
        leader_names: set[str] | None = None,
    ) -> GraphBundle:
        bundle = GraphBundle()
        docs = raw_data.get("docs") or []
        bundle.metrics["hal_pubs"] = len(docs)

        project_id = f"project:{anr_code}"
        cfp_id = f"cfp:{anr_code}"
        normalized_leaders = {_norm_person(n) for n in (leader_names or set()) if n}

        struct_ror_map: dict[str, str] = {str(k): v for k, v in HAL_STRUCT_ROR_MAP.items()}
        struct_ror_map.update(raw_data.get("structRorMap") or {})
        utc_code = self.normalize_ror_code(UTC_ROR_ID)

        for doc in docs:
            hal_id = _first_str(doc.get("halId_s"))
            doi = _first_str(doc.get("doiId_s")).replace("https://doi.org/", "").strip()
            pub_id = f"pub:doi:{doi}" if doi else f"pub:hal:{hal_id}"
            pub_date = _first_str(doc.get("publicationDate_s")) or _first_str(doc.get("producedDate_s"))
            pub_year = int(doc.get("publicationDateY_i") or (pub_date[:4] if len(pub_date) >= 4 and pub_date[:4].isdigit() else 0))
            pub_cls = _hal_pub_cls(_first_str(doc.get("docType_s")))
            keywords = doc.get("keyword_s") if isinstance(doc.get("keyword_s"), list) else []

            pub_obj = pub_cls(
                id=pub_id,
                title=_first_str(doc.get("title_s")),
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
            # Do not let a secondary HAL deposit (e.g., VIDEO with same DOI) overwrite a typed article/paper
            if pub_id in bundle.publications and pub_table == "Publication":
                continue
            bundle.publications[pub_id] = pub_obj

            bundle.edges.append(
                EdgeRecord("HAS_RESEARCH_PRODUCT", "Project", project_id, pub_table, pub_id, {"source": self.source_code})
            )
            bundle.edges.append(
                EdgeRecord("FUNDED_BY", pub_table, pub_id, "CallForProject", cfp_id, {"source": self.source_code})
            )

            # Containers from HAL (Journal / Conference / Book)
            if pub_table == "JournalArticle" and doc.get("journalTitle_s"):
                j_title = _first_str(doc.get("journalTitle_s"))
                j_issn = _first_str(doc.get("journalIssn_s"))
                j_id = f"journal:issn:{j_issn}" if j_issn else f"journal:{self.slug(j_title)}"
                bundle.journals[j_id] = Journal(
                    id=j_id,
                    title=j_title,
                    issn=j_issn,
                    eissn=_first_str(doc.get("journalEissn_s")),
                    publisher=_first_str(doc.get("journalPublisher_s")),
                    source=self.source_code,
                )
                bundle.edges.append(
                    EdgeRecord("PUBLISHED_IN", "JournalArticle", pub_id, "Journal", j_id, {"source": self.source_code})
                )
            elif pub_table == "ConferencePaper" and doc.get("conferenceTitle_s"):
                c_title = _first_str(doc.get("conferenceTitle_s"))
                c_id = f"conference:{self.slug(c_title)}"
                bundle.conferences[c_id] = Conference(
                    id=c_id,
                    title=c_title,
                    start_date=_first_str(doc.get("conferenceStartDate_s")),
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
                b_id = f"book:{self.slug(b_title)}"
                pubs_list = doc.get("publisher_s") if isinstance(doc.get("publisher_s"), list) else []
                bundle.books[b_id] = Book(
                    id=b_id,
                    title=b_title,
                    isbn=_first_str(doc.get("isbn_s")),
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
                # Build HAL parent link (e.g., spi.auto -> spi, info.info-rb -> info)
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

            # Link publication & project to leaf HAL domains
            leaf_codes = [c for c in set(seen_codes) if "." in c] or list(set(seen_codes))
            for code in leaf_codes:
                dom_id = f"domain:hal:{code}"
                bundle.edges.append(
                    EdgeRecord("COVERS_DOMAIN", pub_table, pub_id, "Domain", dom_id, {"score": 1.0, "source": self.source_code})
                )
                bundle.edges.append(
                    EdgeRecord("TARGETS_DOMAIN", "Project", project_id, "Domain", dom_id, {"source": self.source_code})
                )

            # Queue HAL ORCIDs for authoritative verification & enrichment by ORCIDAdapter
            for raw_orcid in doc.get("authORCIDIdExt_s") or []:
                if raw_orcid:
                    bundle.orcid_ids_to_resolve.add(str(raw_orcid))

            # Per-author exact affiliations from HAL authIdHasStructure_fs (NEVER broadcast doc-level structs)
            author_structs = _parse_author_structures(doc.get("authIdHasStructure_fs"))
            author_primary_structs = _parse_author_structures(doc.get("authIdHasPrimaryStructure_fs"))

            # Authors + Contextual Affiliations (with role = 'leader' | 'member')
            full_names = doc.get("authFullName_s") or []
            first_names = doc.get("authFirstName_s") or []
            last_names = doc.get("authLastName_s") or []
            id_hals = doc.get("authIdHal_s") or []

            for idx, full_name in enumerate(full_names):
                fn = first_names[idx] if idx < len(first_names) else full_name.split()[0]
                ln = last_names[idx] if idx < len(last_names) else " ".join(full_name.split()[1:])
                id_hal = id_hals[idx] if idx < len(id_hals) else ""
                norm_name = _norm_person(full_name)
                author_id = f"author:{self.slug(norm_name)}"
                is_leader = norm_name in normalized_leaders
                role = "leader" if is_leader else "member"

                # Resolve ONLY this specific author's structures on this paper (empty if absent in HAL)
                my_structs = author_structs.get(norm_name, [])
                my_primary = author_primary_structs.get(norm_name, [])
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
                bundle.edges.append(
                    EdgeRecord("PARTICIPATED_AT", "Author", author_id, "Project", project_id, {"source": self.source_code})
                )
                if is_leader:
                    bundle.edges.append(
                        EdgeRecord("IS_RESPONSIBLE_FOR", "Author", author_id, "Project", project_id, {"source": self.source_code})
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
