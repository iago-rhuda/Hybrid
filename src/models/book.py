"""Book schema based on Hybrid-collaborator-recommendation-system/src/models/book.py."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Book:
    """Book node schema (authoritative source: OpenAlex primary_location.source)."""

    id: str
    title: str
    isbn: str = ""
    publisher: list[str] = field(default_factory=list)
    provisional: bool = False
    source: str = "OALEX"

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "isbn": self.isbn,
            "publisher": ", ".join(self.publisher),
            "provisional": self.provisional,
            "source": self.source,
        }
