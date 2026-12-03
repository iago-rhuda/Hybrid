"""Person & Author schemas based on Hybrid-collaborator-recommendation-system/src/models/author.py."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Person:
    """Base person schema (authoritative source: OpenAlex authorships)."""

    id: str
    first_name: str
    last_name: str
    orcid_id: str = ""
    primary_affiliation: str = ""
    is_utc_primary: bool = False
    source: str = "OALEX"

    @property
    def full_name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part).strip()

    @property
    def node_table(self) -> str:
        return type(self).__name__

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "orcid_id": self.orcid_id,
            "primary_affiliation": self.primary_affiliation,
            "is_utc_primary": self.is_utc_primary,
            "source": self.source,
        }


@dataclass(frozen=True)
class Author(Person):
    """Author specialization of Person (Marie-Hélène Abel: an Author is a Person who publishes)."""

    pass
