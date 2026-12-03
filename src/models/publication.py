"""Publication models based on Hybrid-collaborator-recommendation-system/src/models/publication.py."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Publication:
    """Base publication schema (authoritative source: OpenAlex for ToICar works)."""

    id: str
    title: str
    abstract: str = ""
    keywords: list[str] = field(default_factory=list)
    language: str = ""
    publication_date: str = ""
    publication_year: int = 0
    doi: str = ""
    uri: str = ""
    citation_count: int = 0
    source: str = "OALEX"

    @property
    def node_table(self) -> str:
        return type(self).__name__

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "abstract": self.abstract,
            "keywords": ", ".join(self.keywords),
            "language": self.language,
            "publication_date": self.publication_date,
            "publication_year": self.publication_year,
            "doi": self.doi,
            "uri": self.uri,
            "citation_count": self.citation_count,
            "source": self.source,
        }


@dataclass(frozen=True)
class JournalArticle(Publication):
    pass


@dataclass(frozen=True)
class ConferencePaper(Publication):
    pass


@dataclass(frozen=True)
class BookChapter(Publication):
    pass
