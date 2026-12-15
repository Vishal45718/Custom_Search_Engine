"""SQLite-backed local query cache for Exa search results."""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any, Sequence


DEFAULT_CACHE_PATH = Path(".cache") / "exa_cache.db"

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS search_cache (
    cache_key TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    params_json TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""


@dataclass(frozen=True)
class CacheEntry:
    """Represents a valid cached search response retrieved from SQLite."""

    cache_key: str
    payload: dict[str, Any]
    created_at: str


def _canonicalize_domains(domains: Sequence[str] | None) -> list[str]:
    """Normalize domain filters for deterministic cache key generation."""
    if not domains:
        return []
    return sorted({d.strip().lower() for d in domains if d and d.strip()})


def build_cache_params(
    *,
    query: str,
    num_results: int,
    search_type: str,
    include_domains: Sequence[str] | None = None,
    exclude_domains: Sequence[str] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    highlights: Any = False,
    text: Any = False,
    text_max_chars: int | None = None,
    preset: str | None = None,
) -> dict[str, Any]:
    """Build a canonical, secret-free dictionary of search parameters."""
    params: dict[str, Any] = {
        "query": query,
        "num_results": int(num_results),
        "search_type": str(search_type),
        "include_domains": _canonicalize_domains(include_domains),
        "exclude_domains": _canonicalize_domains(exclude_domains),
        "start_date": start_date or None,
        "highlights": highlights,
        "text": text,
    }
    if end_date is not None:
        params["end_date"] = end_date
    if text_max_chars is not None:
        params["text_max_chars"] = int(text_max_chars)
    if preset is not None:
        params["preset"] = preset
    return params


def compute_cache_key(
    *,
    query: str,
    num_results: int,
    search_type: str,
    include_domains: Sequence[str] | None = None,
    exclude_domains: Sequence[str] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    highlights: Any = False,
    text: Any = False,
    text_max_chars: int | None = None,
    preset: str | None = None,
) -> str:
    """Compute a deterministic SHA-256 hash for a normalized search request."""
    params = build_cache_params(
        query=query,
        num_results=num_results,
        search_type=search_type,
        include_domains=include_domains,
        exclude_domains=exclude_domains,
        start_date=start_date,
        end_date=end_date,
        highlights=highlights,
        text=text,
        text_max_chars=text_max_chars,
        preset=preset,
    )
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _is_valid_payload(payload: Any) -> bool:
    """Validate that a deserialized cache payload has the expected structure."""
    if not isinstance(payload, dict):
        return False
    results = payload.get("results")
    if not isinstance(results, list):
        return False
    return all(isinstance(item, dict) for item in results)


class SearchCache:
    """Manages local SQLite storage for Exa search responses."""

    def __init__(self, db_path: str | Path = DEFAULT_CACHE_PATH) -> None:
        self.db_path = Path(db_path)
        self._ensure_initialized()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.db_path, timeout=10.0)

    def _ensure_initialized(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(_CREATE_TABLE_SQL)

    def get(self, cache_key: str, *, ttl_seconds: int | None = None) -> CacheEntry | None:
        """Retrieve a cached entry by key, returning None on miss, expiry, or corrupt data."""
        try:
            with closing(self._connect()) as conn:
                with conn:
                    conn.execute(_CREATE_TABLE_SQL)
                    row = conn.execute(
                        "SELECT response_json, created_at FROM search_cache WHERE cache_key = ?",
                        (cache_key,),
                    ).fetchone()
        except sqlite3.DatabaseError:
            return None

        if row is None:
            return None

        response_json, created_at = row
        try:
            payload = json.loads(response_json)
        except (TypeError, json.JSONDecodeError):
            self.delete(cache_key)
            return None

        if not _is_valid_payload(payload) or not isinstance(created_at, str):
            self.delete(cache_key)
            return None

        if ttl_seconds is not None:
            try:
                created_dt = datetime.fromisoformat(created_at)
                if created_dt.tzinfo is None:
                    created_dt = created_dt.replace(tzinfo=timezone.utc)
            except ValueError:
                self.delete(cache_key)
                return None

            age_seconds = (datetime.now(timezone.utc) - created_dt).total_seconds()
            if ttl_seconds == 0 or age_seconds > ttl_seconds:
                self.delete(cache_key)
                return None

        return CacheEntry(cache_key=cache_key, payload=payload, created_at=created_at)

    def set(
        self,
        cache_key: str,
        *,
        query: str,
        params: dict[str, Any],
        payload: dict[str, Any],
    ) -> str:
        """Store or update a cached search response with a UTC timestamp."""
        created_at = datetime.now(timezone.utc).isoformat()
        safe_params = {k: v for k, v in params.items() if "api_key" not in k.lower()}
        safe_payload = {k: v for k, v in payload.items() if "api_key" not in k.lower()}
        params_json = json.dumps(safe_params, sort_keys=True, ensure_ascii=False)
        response_json = json.dumps(safe_payload, ensure_ascii=False)

        with closing(self._connect()) as conn:
            with conn:
                conn.execute(_CREATE_TABLE_SQL)
                conn.execute(
                    """
                    INSERT INTO search_cache (cache_key, query, params_json, response_json, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        query = excluded.query,
                        params_json = excluded.params_json,
                        response_json = excluded.response_json,
                        created_at = excluded.created_at
                    """,
                    (cache_key, query, params_json, response_json, created_at),
                )
        return created_at

    def delete(self, cache_key: str) -> None:
        """Remove a single cache entry if present."""
        try:
            with closing(self._connect()) as conn:
                with conn:
                    conn.execute("DELETE FROM search_cache WHERE cache_key = ?", (cache_key,))
        except sqlite3.DatabaseError:
            return

    def clear(self) -> None:
        """Remove all entries from the cache table."""
        try:
            with closing(self._connect()) as conn:
                with conn:
                    conn.execute(_CREATE_TABLE_SQL)
                    conn.execute("DELETE FROM search_cache")
        except sqlite3.DatabaseError:
            return
