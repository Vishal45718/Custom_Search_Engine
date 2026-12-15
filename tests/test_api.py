"""API tests for api.py using FastAPI TestClient and mocked Exa clients."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi.testclient import TestClient

from api import create_app
from search_engine import ExaSearchEngine


@dataclass
class FakeResult:
    title: str | None
    url: str
    published_date: str | None = None
    author: str | None = None
    highlights: list[str] | None = None
    text: str | None = None


@dataclass
class FakeResponse:
    results: list[FakeResult] = field(default_factory=list)
    resolved_search_type: str = "auto"
    request_id: str = "req_api"


class FakeExaClient:
    def __init__(self, response: FakeResponse | None = None, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.response = response or FakeResponse(
            results=[
                FakeResult(
                    title="Exa API Result",
                    url="https://docs.exa.ai/reference/search",
                    published_date="2025-04-12",
                    author="Exa Engineering",
                    highlights=["Exa provides neural and keyword search."],
                    text="Detailed full-text content from Exa documentation.",
                )
            ]
        )
        self.error = error

    def search(self, query: str, **kwargs: Any) -> FakeResponse:
        self.calls.append((query, kwargs))
        if self.error is not None:
            raise self.error
        return self.response


def test_health_and_presets_endpoints(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    engine = ExaSearchEngine(
        client=FakeExaClient(),
        cache_path=tmp_path / ".cache" / "exa_cache.db",
        dotenv_path=tmp_path / ".env",
    )
    client = TestClient(create_app(engine=engine))

    health_resp = client.get("/api/health")
    assert health_resp.status_code == 200
    health_data = health_resp.json()
    assert health_data["status"] == "ok"
    assert health_data["api_key_configured"] is False
    assert health_data["presets"] == ["general", "docs", "research", "news"]

    monkeypatch.setenv("EXA_API_KEY", "test-configured-key")
    assert client.get("/api/health").json()["api_key_configured"] is True

    presets_resp = client.get("/api/presets")
    assert presets_resp.status_code == 200
    presets = presets_resp.json()
    names = [p["name"] for p in presets]
    assert names == ["general", "docs", "research", "news"]
    research = next(p for p in presets if p["name"] == "research")
    assert research["search_type"] == "neural"
    assert research["num_results"] == 10


def test_search_endpoint_live_and_cache_provenance(tmp_path) -> None:
    fake_exa = FakeExaClient()
    engine = ExaSearchEngine(client=fake_exa, cache_path=tmp_path / ".cache" / "exa_cache.db")
    client = TestClient(create_app(engine=engine))

    payload = {
        "query": "retrieval augmented generation",
        "preset": "general",
        "search_type": "neural",
        "num_results": 7,
        "include_domains": ["arxiv.org", "docs.exa.ai"],
        "exclude_domains": ["reddit.com"],
        "start_date": "2025-01-01",
        "end_date": "2025-12-31",
        "highlights": True,
        "text": True,
        "text_max_chars": 1200,
        "use_cache": True,
    }

    first = client.post("/api/search", json=payload)
    assert first.status_code == 200
    data1 = first.json()
    assert data1["source"] == "LIVE EXA"
    assert data1["from_cache"] is False
    assert data1["cached_at"] is None
    assert data1["preset"] is None
    assert data1["search_type"] == "neural"
    assert data1["result_count"] == 1
    assert data1["results"][0]["title"] == "Exa API Result"
    assert data1["results"][0]["source"] == "docs.exa.ai"
    assert data1["results"][0]["highlights"] == ["Exa provides neural and keyword search."]
    assert data1["results"][0]["text"] == "Detailed full-text content from Exa documentation."

    sent_query, sent_kwargs = fake_exa.calls[0]
    assert sent_query == "retrieval augmented generation"
    assert sent_kwargs["num_results"] == 7
    assert sent_kwargs["type"] == "neural"
    assert sent_kwargs["include_domains"] == ["arxiv.org", "docs.exa.ai"]
    assert sent_kwargs["exclude_domains"] == ["reddit.com"]
    assert sent_kwargs["start_published_date"] == "2025-01-01"
    assert sent_kwargs["end_published_date"] == "2025-12-31"
    assert sent_kwargs["contents"] == {"highlights": True, "text": {"max_characters": 1200}}

    # Second identical request hits SQLite cache
    second = client.post("/api/search", json=payload)
    assert second.status_code == 200
    data2 = second.json()
    assert data2["source"] == "CACHE"
    assert data2["from_cache"] is True
    assert data2["cached_at"] is not None
    assert len(fake_exa.calls) == 1

    # Bypassing cache triggers a fresh live call
    bypass = client.post("/api/search", json={**payload, "use_cache": False})
    assert bypass.status_code == 200
    assert bypass.json()["source"] == "LIVE EXA"
    assert len(fake_exa.calls) == 2


def test_search_endpoint_applies_preset_and_allows_overrides(tmp_path) -> None:
    fake_exa = FakeExaClient()
    engine = ExaSearchEngine(client=fake_exa, cache_path=tmp_path / ".cache" / "exa_cache.db")
    client = TestClient(create_app(engine=engine))

    resp = client.post(
        "/api/search",
        json={"query": "attention mechanisms", "preset": "research", "search_type": "keyword"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["preset"] == "research"
    assert body["search_type"] == "keyword"
    assert body["num_results"] == 10
    assert fake_exa.calls[0][1]["type"] == "keyword"
    assert fake_exa.calls[0][1]["num_results"] == 10
    assert fake_exa.calls[0][1]["include_domains"] == ["arxiv.org", "nature.com", "semanticscholar.org"]


def test_search_endpoint_validation_errors(tmp_path) -> None:
    engine = ExaSearchEngine(client=FakeExaClient(), cache_path=tmp_path / ".cache" / "exa_cache.db")
    client = TestClient(create_app(engine=engine))

    assert client.post("/api/search", json={"query": "   "}).status_code == 422
    assert client.post("/api/search", json={"query": "ai", "start_date": "2025-99-99"}).status_code == 422
    assert client.post("/api/search", json={"query": "ai", "num_results": 0}).status_code == 422
    assert client.post("/api/search", json={"query": "ai", "num_results": 26}).status_code == 422


def test_search_endpoint_maps_configuration_and_api_errors(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EXA_API_KEY", raising=False)

    unconfigured_engine = ExaSearchEngine(
        cache_path=tmp_path / ".cache" / "exa_cache.db",
        dotenv_path=tmp_path / ".env",
    )
    unconfigured_client = TestClient(create_app(engine=unconfigured_engine))
    missing_key_resp = unconfigured_client.post("/api/search", json={"query": "test"})
    assert missing_key_resp.status_code == 503
    assert "EXA_API_KEY" in missing_key_resp.json()["detail"]

    failing_exa = FakeExaClient(error=ValueError("Upstream 401 for secret-key-xyz"))
    failing_engine = ExaSearchEngine(
        api_key="secret-key-xyz",
        client=failing_exa,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )
    failing_client = TestClient(create_app(engine=failing_engine))
    api_err_resp = failing_client.post("/api/search", json={"query": "test"})
    assert api_err_resp.status_code == 502
    assert "secret-key-xyz" not in api_err_resp.json()["detail"]
