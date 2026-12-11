"""Dedicated API adapters (one isolated module per external data source)."""

from src.adapters.base import BaseSourceAdapter
from src.adapters.hal import HALAdapter
from src.adapters.openaire import OpenAIREAdapter
from src.adapters.openalex import OpenAlexAdapter
from src.adapters.orcid import ORCIDAdapter
from src.adapters.ror import RORAdapter
from src.adapters.scanr import ScanRAdapter

__all__ = [
    "BaseSourceAdapter",
    "HALAdapter",
    "ORCIDAdapter",
    "OpenAIREAdapter",
    "OpenAlexAdapter",
    "RORAdapter",
    "ScanRAdapter",
]
