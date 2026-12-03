"""Organization & Laboratory schemas aligned with the updated Graph.png.

- Organization (base)
  ├── University     (ROR type: 'education')
  ├── Company        (ROR type: 'company')
  └── FundingAgency  (ROR type: 'funder')
- Laboratory         (separate class, ROR type: 'facility', linked via PART_OF -> University | Company)

Sole authoritative source: ROR API v2.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Organization:
    """Base organization schema (sole authoritative source: ROR API v2)."""

    id: str
    name: str
    acronym: str = ""
    country: str = ""
    city: str = ""
    status: str = ""
    ror: str = ""
    isni: str = ""
    wikidata: str = ""
    source: str = "ROR"

    @property
    def node_table(self) -> str:
        return type(self).__name__

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "acronym": self.acronym,
            "country": self.country,
            "city": self.city,
            "status": self.status,
            "ror": self.ror,
            "isni": self.isni,
            "wikidata": self.wikidata,
            "source": self.source,
        }


@dataclass(frozen=True)
class University(Organization):
    """University / higher-education institution (e.g., UTC)."""

    pass


@dataclass(frozen=True)
class Company(Organization):
    """Industrial partner / company."""

    siren: str = ""

    def to_kuzu_dict(self) -> dict:
        d = super().to_kuzu_dict()
        d["siren"] = self.siren
        return d


@dataclass(frozen=True)
class FundingAgency(Organization):
    """Funding agency (e.g., ANR, CNRS)."""

    pass


@dataclass(frozen=True)
class Laboratory(Organization):
    """Research laboratory (separate class from University, e.g., Heudiasyc -[:PART_OF]-> UTC)."""

    rnsr: str = ""

    def to_kuzu_dict(self) -> dict:
        d = super().to_kuzu_dict()
        d["rnsr"] = self.rnsr
        return d
