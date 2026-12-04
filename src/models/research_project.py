"""ResearchProject & CallForProject schemas based on Hybrid-collaborator-recommendation-system/src/models/research_project.py."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResearchProject:
    """Research project schema (authoritative source: OpenAIRE; fallback OpenAlex Award if absent in OpenAIRE)."""

    id: str
    reference: str
    acronym: str
    title: str
    funding_source: str = "ANR"
    summary: str = ""
    start_date: str = ""
    end_date: str = ""
    source: str = "OAIRE"

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "reference": self.reference,
            "acronym": self.acronym,
            "title": self.title,
            "funding_source": self.funding_source,
            "summary": self.summary,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "source": self.source,
        }


@dataclass(frozen=True)
class CallForProject:
    """Call for Project (award/call) schema (reference, scheme, amount, dates; authoritative source: OpenAlex Award)."""

    id: str
    reference: str
    openalex_award_id: str = ""
    scheme: str = ""
    amount: float = 0.0
    currency: str = "EUR"
    start_date: str = ""
    end_date: str = ""
    source: str = "OALEX"

    def to_kuzu_dict(self) -> dict:
        return {
            "id": self.id,
            "reference": self.reference,
            "openalex_award_id": self.openalex_award_id,
            "scheme": self.scheme,
            "amount": self.amount,
            "currency": self.currency,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "source": self.source,
        }
