"""GraphBundle & EdgeRecord: source-agnostic container enforcing single authoritative source per entity."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.models.author import Person
from src.models.author_organization import AuthorOrganization
from src.models.book import Book
from src.models.conference import Conference
from src.models.identity import PUBLICATION_PRECEDENCE
from src.models.journal import Journal
from src.models.organization import Organization
from src.models.patent import Patent
from src.models.publication import Publication
from src.models.research_domain import ResearchDomain
from src.models.research_project import CallForProject, ResearchProject


@dataclass(frozen=True)
class EdgeRecord:
    rel_type: str
    from_table: str
    from_id: str
    to_table: str
    to_id: str
    props: dict[str, Any] = field(default_factory=dict)


@dataclass
class GraphBundle:
    """Container of typed nodes and edges produced by adapters (no duplicate multi-API attributes)."""

    projects: dict[str, ResearchProject] = field(default_factory=dict)
    call_for_projects: dict[str, CallForProject] = field(default_factory=dict)
    publications: dict[str, Publication] = field(default_factory=dict)
    journals: dict[str, Journal] = field(default_factory=dict)
    conferences: dict[str, Conference] = field(default_factory=dict)
    books: dict[str, Book] = field(default_factory=dict)
    organizations: dict[str, Organization] = field(default_factory=dict)
    persons: dict[str, Person] = field(default_factory=dict)
    affiliations: dict[str, AuthorOrganization] = field(default_factory=dict)
    domains: dict[str, ResearchDomain] = field(default_factory=dict)
    patents: dict[str, Patent] = field(default_factory=dict)
    ror_ids_to_resolve: set[str] = field(default_factory=set)
    orcid_ids_to_resolve: set[str] = field(default_factory=set)
    edges: list[EdgeRecord] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    def merge(self, other: GraphBundle) -> None:
        """Combine bundles keeping exactly ONE authoritative record per entity (no mixed-API attributes)."""
        for attr in (
            "projects",
            "call_for_projects",
            "publications",
            "journals",
            "conferences",
            "books",
            "organizations",
            "persons",
            "affiliations",
            "domains",
            "patents",
        ):
            target: dict[str, Any] = getattr(self, attr)
            incoming: dict[str, Any] = getattr(other, attr)
            for key, rec in incoming.items():
                if key not in target:
                    target[key] = rec
                elif attr == "publications":
                    # Allow a typed subclass (JournalArticle/ConferencePaper/BookChapter/Patent)
                    # to upgrade a generic Publication record, never the reverse.
                    cur_prec = PUBLICATION_PRECEDENCE.get(target[key].node_table, 0)
                    inc_prec = PUBLICATION_PRECEDENCE.get(rec.node_table, 0)
                    if inc_prec > cur_prec:
                        target[key] = rec

        self.ror_ids_to_resolve.update(other.ror_ids_to_resolve)
        self.orcid_ids_to_resolve.update(other.orcid_ids_to_resolve)

        seen_edges = {(e.rel_type, e.from_id, e.to_id) for e in self.edges}
        for edge in other.edges:
            sig = (edge.rel_type, edge.from_id, edge.to_id)
            if sig not in seen_edges:
                self.edges.append(edge)
                seen_edges.add(sig)
        self.metrics.update(other.metrics)
