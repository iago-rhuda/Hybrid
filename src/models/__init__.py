"""Canonical graph models based on Hybrid-collaborator-recommendation-system/src/models."""

from src.models.author import Author, Person
from src.models.author_organization import AuthorOrganization, affiliation_identifier
from src.models.book import Book
from src.models.bundle import EdgeRecord, GraphBundle
from src.models.conference import Conference
from src.models.journal import Journal
from src.models.organization import Company, FundingAgency, Laboratory, Organization, University
from src.models.patent import Patent
from src.models.publication import BookChapter, ConferencePaper, JournalArticle, Publication
from src.models.research_domain import ResearchDomain
from src.models.research_project import CallForProject, ResearchProject

__all__ = [
    "Author",
    "AuthorOrganization",
    "Book",
    "BookChapter",
    "CallForProject",
    "Company",
    "Conference",
    "ConferencePaper",
    "EdgeRecord",
    "FundingAgency",
    "GraphBundle",
    "Journal",
    "JournalArticle",
    "Laboratory",
    "Organization",
    "Patent",
    "Person",
    "Publication",
    "ResearchDomain",
    "ResearchProject",
    "University",
    "affiliation_identifier",
]
