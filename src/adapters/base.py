"""Abstract base adapter providing shared HTTP client, caching, and GraphBundle contract."""

from __future__ import annotations

import hashlib
import json
import random
import time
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
    def request_with_retry(
        client: httpx.Client,
        method: str,
        url: str,
        *,
        max_retries: int = 5,
        base_delay: float = 0.6,
        retry_statuses: tuple[int, ...] = (429, 500, 502, 503, 504),
        **kwargs: Any,
    ) -> httpx.Response:
        """Execute an HTTP request with exponential backoff + jitter on transient errors & rate limits."""
        last_exc: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                resp = client.request(method, url, **kwargs)
                if resp.status_code not in retry_statuses or attempt == max_retries:
                    return resp
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.replace(".", "", 1).isdigit():
                    delay = min(30.0, float(retry_after))
                else:
                    delay = min(30.0, base_delay * (2**attempt) + random.uniform(0.05, 0.35))
                time.sleep(delay)
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt == max_retries:
                    raise
                delay = min(30.0, base_delay * (2**attempt) + random.uniform(0.05, 0.35))
                time.sleep(delay)
        assert last_exc is not None
        raise last_exc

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
