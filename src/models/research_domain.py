"""ResearchDomain schema based on Hybrid-collaborator-recommendation-system/src/models/research_domain.py."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResearchDomain:
    """Research domain node schema (sole authoritative source: OpenAlex Topics)."""

    id: str
    name: str
    level: str = ""
    scheme: str = "OpenAlexTopics"
    source: str = "OALEX"

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "level": self.level,
            "scheme": self.scheme,
            "source": self.source,
        }
