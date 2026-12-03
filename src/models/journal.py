"""Journal schema based on Hybrid-collaborator-recommendation-system/src/models/journal.py."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Journal:
    """Journal node schema (authoritative source: OpenAlex primary_location.source)."""

    id: str
    title: str
    abbreviated_title: str = ""
    issn: str = ""
    eissn: str = ""
    publisher: str = ""
    url: str = ""
    source: str = "OALEX"

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "abbreviated_title": self.abbreviated_title,
            "issn": self.issn,
            "eissn": self.eissn,
            "publisher": self.publisher,
            "url": self.url,
            "source": self.source,
        }
