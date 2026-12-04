"""AuthorOrganization (Person - Affiliation) schema with role ('leader' | 'member') & affiliation_date."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass


def affiliation_identifier(publication_id: str, author_id: str, organization_id: str) -> str:
    """Deterministic SHA-256 identifier for an (Author, Organization, Publication) affiliation."""
    identity = json.dumps([publication_id, author_id, organization_id], ensure_ascii=False, separators=(",", ":"))
    return "affiliation:v1:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


@dataclass(frozen=True)
class AuthorOrganization:
    """Contextual Person - Affiliation node (Author + Organization + Publication + Date + Role).

    role: 'leader' (project coordinator / PI) or 'member' (project member).
    """

    id: str
    publication_id: str
    author_id: str
    organization_id: str
    affiliation_date: str = ""
    role: str = "member"  # 'leader' | 'member'
    author_rank: int = 0
    is_corresponding: bool = False
    source: str = "HAL"

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "publication_id": self.publication_id,
            "author_id": self.author_id,
            "organization_id": self.organization_id,
            "affiliation_date": self.affiliation_date,
            "role": self.role,
            "author_rank": self.author_rank,
            "is_corresponding": self.is_corresponding,
            "source": self.source,
        }
