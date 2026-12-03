"""Conference schema based on Hybrid-collaborator-recommendation-system/src/models/conference.py."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Conference:
    """Conference node schema (authoritative source: OpenAlex primary_location.source)."""

    id: str
    title: str
    start_date: str = ""
    end_date: str = ""
    city: str = ""
    country: str = ""
    source: str = "OALEX"

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "city": self.city,
            "country": self.country,
            "source": self.source,
        }
