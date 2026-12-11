"""Unit & integration tests for mass-scale collision protections, pagination, and entity resolution."""

from __future__ import annotations

from src.adapters.hal import HALAdapter
from src.models import GraphBundle, JournalArticle, Publication
from src.models.identity import (
    ANR_ROR_ID,
    EU_COMMISSION_ROR_ID,
    canonical_author_id,
    infer_funder_ror,
    normalize_conference_key,
    normalize_doi,
    normalize_orcid,
    normalize_project_ref,
)


def test_homonyms_at_different_structures_do_not_collide() -> None:
    """Two different researchers named 'Jean Martin' at different labs must get distinct IDs."""
    id_utc = canonical_author_id("Jean Martin", struct_scope="93027")
    id_inria = canonical_author_id("Jean Martin", struct_scope="300009")
    assert id_utc != id_inria


def test_persistent_author_ids_deduplicate_name_variants() -> None:
    """Same researcher with idHal or ORCID must merge even if spelling/abbreviation differs."""
    a1 = canonical_author_id("Joelle Al Hage", id_hal="joelle-al-hage")
    a2 = canonical_author_id("J. Al Hage", id_hal="JOELLE-AL-HAGE")
    assert a1 == a2 == "author:idhal:joelle-al-hage"

    o1 = canonical_author_id("Philippe Bonnifait", orcid="https://orcid.org/0000-0002-5842-1399")
    o2 = canonical_author_id("P. Bonnifait", orcid="0000-0002-5842-1399")
    assert o1 == o2 == "author:orcid:0000-0002-5842-1399"


def test_doi_and_conference_and_project_normalization() -> None:
    assert normalize_doi("https://doi.org/10.1109/IVS.2024.123") == "10.1109/ivs.2024.123"
    assert normalize_doi("DOI:10.1109/ivs.2024.123 ") == "10.1109/ivs.2024.123"
    assert normalize_orcid("https://orcid.org/0000-0002-1958-1592") == "0000-0002-1958-1592"
    assert normalize_orcid("not-an-orcid") == ""
    assert normalize_project_ref("anr 21 ce33 0012") == "ANR-21-CE33-0012"

    c1 = normalize_conference_key("28th International Conference on Information Fusion", "2025-07-07")
    c2 = normalize_conference_key("International Conference on Information Fusion 2025", 2025)
    assert c1 == c2


def test_dynamic_funder_inference() -> None:
    assert infer_funder_ror("ANR-21-CE33-0012") == ("ANR", ANR_ROR_ID)
    assert infer_funder_ror("HORIZON-CL4-2023-101092") == ("European Commission", EU_COMMISSION_ROR_ID)
    assert infer_funder_ror("H2020-871234") == ("European Commission", EU_COMMISSION_ROR_ID)


def test_publication_subclass_precedence_in_bundle_merge() -> None:
    """Generic Publication (e.g. HAL VIDEO with same DOI) must never overwrite a typed JournalArticle."""
    b_art = GraphBundle()
    b_art.publications["pub:doi:10.1038/test"] = JournalArticle(
        id="pub:doi:10.1038/test", title="Typed Article", source="HAL"
    )
    b_vid = GraphBundle()
    b_vid.publications["pub:doi:10.1038/test"] = Publication(
        id="pub:doi:10.1038/test", title="Companion Video", source="HAL"
    )

    # Order 1: Article first, Video second -> stays JournalArticle
    b1 = GraphBundle()
    b1.merge(b_art)
    b1.merge(b_vid)
    assert b1.publications["pub:doi:10.1038/test"].node_table == "JournalArticle"

    # Order 2: Video first, Article second -> upgrades to JournalArticle
    b2 = GraphBundle()
    b2.merge(b_vid)
    b2.merge(b_art)
    assert b2.publications["pub:doi:10.1038/test"].node_table == "JournalArticle"


def test_hal_secondary_title_year_dedup_and_multi_project_discovery() -> None:
    """Docs with same title+year (one with DOI, one without) merge, and mass UTC mode discovers ANR+EU projects."""
    adapter = HALAdapter()
    raw = {
        "structRorMap": {"93027": "https://ror.org/04y5kwa70"},
        "docs": [
            {
                "halId_s": "hal-0001",
                "docType_s": "ART",
                "title_s": ["Collaborative Integrity for Robots"],
                "doiId_s": "10.1109/TEST.2025.001",
                "publicationDate_s": "2025-05-01",
                "publicationDateY_i": 2025,
                "anrProjectReference_s": ["ANR-21-CE33-0012"],
                "europeanProjectReference_s": ["HORIZON-CL4-2024-999999"],
                "authFullName_s": ["Joelle Al Hage"],
                "authFullNameIdHal_fs": ["Joelle Al Hage_FacetSep_joelle-al-hage"],
                "authIdHasStructure_fs": ["123-456_FacetSep_Joelle Al Hage_JoinSep_93027_FacetSep_UTC"],
            },
            {
                "halId_s": "hal-0002",
                "docType_s": "OTHER",
                "title_s": ["Collaborative Integrity for Robots"],
                "publicationDate_s": "2025-05-01",
                "publicationDateY_i": 2025,
                "authFullName_s": ["Joelle Al Hage"],
                "authFullNameIdHal_fs": ["Joelle Al Hage_FacetSep_joelle-al-hage"],
                "authIdHasStructure_fs": ["123-456_FacetSep_Joelle Al Hage_JoinSep_93027_FacetSep_UTC"],
            },
        ],
    }
    bundle = adapter.to_graph_bundle(raw, anr_code=None)
    assert len(bundle.publications) == 1
    assert "pub:doi:10.1109/test.2025.001" in bundle.publications
    assert bundle.publications["pub:doi:10.1109/test.2025.001"].node_table == "JournalArticle"
    assert bundle.metrics["discovered_projects"] == ["ANR-21-CE33-0012", "HORIZON-CL4-2024-999999"]
    assert list(bundle.persons.keys()) == ["author:idhal:joelle-al-hage"]
