"""Abstract base adapter providing shared HTTP client, caching, and GraphBundle contract."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from src.config import HTTP_TIMEOUT, RAW_DIR, USER_AGENT
from src.models import GraphBundle


class BaseSourceAdapter(ABC):
    """Base class for all external API adapters (OpenAIRE, OpenAlex, ROR, scanR)."""

    source_code: str = "UNKNOWN"

    def __init__(self, cache_dir: Path = RAW_DIR, timeout: float = HTTP_TIMEOUT) -> None:
        self.cache_dir = cache_dir
        self.timeout = timeout
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _http_client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self.timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )

    @staticmethod
    def utc_now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def slug(value: str) -> str:
        return hashlib.sha1(value.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def normalize_ror_code(ror: str) -> str:
        return ror.strip().rstrip("/").split("/")[-1]

    def read_cache(self, filename: str) -> Any | None:
        path = self.cache_dir / filename
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return None

    def write_cache(self, filename: str, payload: Any) -> Path:
        path = self.cache_dir / filename
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    @abstractmethod
    def fetch(self, *args: Any, force_refresh: bool = False, **kwargs: Any) -> Any:
        """Fetch raw data from the external API (with local JSON cache support)."""

    @abstractmethod
    def to_graph_bundle(self, raw_data: Any, **kwargs: Any) -> GraphBundle:
        """Transform raw API payload into canonical GraphBundle records and edges."""
