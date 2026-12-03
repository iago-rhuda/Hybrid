"""Patent schema — subclass of Publication (sole authoritative source: scanR / MESR)."""

from __future__ import annotations

from dataclasses import dataclass

from src.models.publication import Publication


@dataclass(frozen=True)
class Patent(Publication):
    """Patent node schema (subclass of Publication; sole authoritative source: scanR)."""

    patent_id: str = ""
    application_date: str = ""
    cpc_class: str = ""
    source: str = "SCANR"

    def to_kuzu_dict(self) -> dict:
        d = super().to_kuzu_dict()
        d["patent_id"] = self.patent_id
        d["application_date"] = self.application_date
        d["cpc_class"] = self.cpc_class
        return d
