"""Tests for the SQLite query cache module."""

from __future__ import annotations

from datetime import datetime
import sqlite3

from cache import SearchCache, build_cache_params, compute_cache_key


def test_cache_creates_directory_and_database(tmp_path) -> None:
    db_path = tmp_path / ".cache" / "exa_cache.db"
    assert not db_path.exists()

    cache = SearchCache(db_path)

    assert db_path.parent.is_dir()
    assert db_path.is_file()
    assert cache.get("nonexistent") is None


def test_cache_set_and_get_stores_timestamp_and_omits_api_key(tmp_path) -> None:
    db_path = tmp_path / ".cache" / "exa_cache.db"
    cache = SearchCache(db_path)

    key = compute_cache_key(
        query="python asyncio",
        num_results=5,
        search_type="auto",
        include_domains=["docs.python.org"],
        exclude_domains=["example.com"],
        start_date="2025-01-01",
        highlights=True,
        text=False,
    )
    params = build_cache_params(
        query="python asyncio",
        num_results=5,
        search_type="auto",
        include_domains=["docs.python.org"],
        exclude_domains=["example.com"],
        start_date="2025-01-01",
        highlights=True,
        text=False,
    )
    params["api_key"] = "secret-should-not-be-stored"
    payload = {
        "api_key": "secret-should-not-be-stored",
        "results": [{"title": "Asyncio Docs", "url": "https://docs.python.org/3/library/asyncio.html"}],
    }

    created_at = cache.set(key, query="python asyncio", params=params, payload=payload)
    # Valid ISO-8601 timestamp
    datetime.fromisoformat(created_at)

    entry = cache.get(key)
    assert entry is not None
    assert entry.created_at == created_at
    assert entry.payload["results"][0]["title"] == "Asyncio Docs"
    assert "api_key" not in entry.payload

    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT params_json, response_json FROM search_cache WHERE cache_key = ?",
            (key,),
        ).fetchone()
    assert row is not None
    assert "secret-should-not-be-stored" not in row[0]
    assert "secret-should-not-be-stored" not in row[1]


def test_different_parameters_produce_different_cache_keys() -> None:
    base = dict(
        query="ai search",
        num_results=5,
        search_type="auto",
        include_domains=["arxiv.org"],
        exclude_domains=["reddit.com"],
        start_date="2025-01-01",
        highlights=True,
        text=False,
    )
    base_key = compute_cache_key(**base)

    variants = [
        {**base, "query": "ai agents"},
        {**base, "num_results": 10},
        {**base, "search_type": "neural"},
        {**base, "include_domains": ["nature.com"]},
        {**base, "exclude_domains": ["pinterest.com"]},
        {**base, "start_date": "2025-06-01"},
        {**base, "highlights": False},
        {**base, "text": True},
    ]

    for variant in variants:
        assert compute_cache_key(**variant) != base_key


def test_domain_order_canonicalization_in_cache_key() -> None:
    key1 = compute_cache_key(
        query="search",
        num_results=5,
        search_type="auto",
        include_domains=["B.COM", "a.com"],
    )
    key2 = compute_cache_key(
        query="search",
        num_results=5,
        search_type="auto",
        include_domains=["a.com", "b.com"],
    )
    assert key1 == key2


def test_corrupt_cache_entry_is_handled_gracefully(tmp_path) -> None:
    db_path = tmp_path / ".cache" / "exa_cache.db"
    cache = SearchCache(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO search_cache (cache_key, query, params_json, response_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("bad-json", "q", "{}", "{not-valid-json", "2026-01-01T00:00:00+00:00"),
        )
        conn.execute(
            "INSERT INTO search_cache (cache_key, query, params_json, response_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("bad-shape", "q", "{}", '{"results": "not-a-list"}', "2026-01-01T00:00:00+00:00"),
        )

    assert cache.get("bad-json") is None
    assert cache.get("bad-shape") is None


def test_corrupt_sqlite_file_returns_none_on_get(tmp_path) -> None:
    db_path = tmp_path / ".cache" / "exa_cache.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.write_bytes(b"not a sqlite database")

    # Even if opened on a pre-existing corrupt file when _ensure_initialized isn't called directly
    cache = SearchCache.__new__(SearchCache)
    cache.db_path = db_path
    assert cache.get("anything") is None


def test_different_presets_produce_different_cache_keys() -> None:
    docs_key = compute_cache_key(
        query="python typing",
        num_results=5,
        search_type="keyword",
        include_domains=["docs.python.org"],
        preset="docs",
    )
    research_key = compute_cache_key(
        query="python typing",
        num_results=5,
        search_type="keyword",
        include_domains=["docs.python.org"],
        preset="research",
    )
    no_preset_key = compute_cache_key(
        query="python typing",
        num_results=5,
        search_type="keyword",
        include_domains=["docs.python.org"],
        preset=None,
    )
    assert len({docs_key, research_key, no_preset_key}) == 3


def test_cache_ttl_expiration_evicts_expired_entry(tmp_path) -> None:
    db_path = tmp_path / ".cache" / "exa_cache.db"
    cache = SearchCache(db_path)
    key = compute_cache_key(query="ttl test", num_results=5, search_type="auto")
    cache.set(
        key,
        query="ttl test",
        params={"query": "ttl test"},
        payload={"results": [{"title": "Cached", "url": "https://example.com"}]},
    )

    # Fresh entry is returned when TTL is large
    assert cache.get(key, ttl_seconds=3600) is not None

    # Backdate created_at to 120 seconds ago
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE search_cache SET created_at = ? WHERE cache_key = ?",
            ("2020-01-01T00:00:00+00:00", key),
        )

    assert cache.get(key, ttl_seconds=60) is None
    # Verify expired row was evicted
    assert cache.get(key) is None


