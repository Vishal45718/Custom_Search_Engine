"""Unit tests for the reusable ExaSearchEngine module."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any

from exa_py import ExaTimeoutError
import pytest
import requests

import search_engine as se
from search_engine import (
    ConfigurationError,
    ExaSearchEngine,
    SearchAPIError,
    ValidationError,
    format_results,
)


@dataclass
class FakeResult:
    title: str | None
    url: str
    published_date: str | None = None
    author: str | None = None
    highlights: list[str] | None = None
    text: str | None = None


@dataclass
class FakeSearchResponse:
    results: list[Any] = field(default_factory=list)
    resolved_search_type: str | None = "auto"
    request_id: str | None = "req_123"


class FakeExaClient:
    """In-memory mock Exa client that records every call."""

    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._response = response or FakeSearchResponse(
            results=[
                FakeResult(
                    title="Exa Python Docs",
                    url="https://docs.exa.ai/sdks/python-sdk-specification",
                    published_date="2025-05-01",
                    author="Exa Team",
                    highlights=["Use exa.search() with contents."],
                    text="Full documentation text for Exa Python SDK.",
                )
            ]
        )
        self._error = error

    def search(self, query: str, **kwargs: Any) -> Any:
        self.calls.append((query, kwargs))
        if self._error is not None:
            raise self._error
        return self._response


def test_successful_search_and_parameter_forwarding(tmp_path) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    output = engine.search(
        "retrieval augmented generation",
        num_results=8,
        search_type="neural",
        include_domains=["arxiv.org, nature.com", "arxiv.org"],
        exclude_domains=["reddit.com", "quora.com"],
        start_date="2025-01-15",
        highlights=True,
        text=True,
    )

    assert len(fake_client.calls) == 1
    sent_query, sent_kwargs = fake_client.calls[0]
    assert sent_query == "retrieval augmented generation"
    assert sent_kwargs["num_results"] == 8
    assert sent_kwargs["type"] == "neural"
    assert sent_kwargs["include_domains"] == ["arxiv.org", "nature.com"]
    assert sent_kwargs["exclude_domains"] == ["reddit.com", "quora.com"]
    assert sent_kwargs["start_published_date"] == "2025-01-15"
    assert sent_kwargs["contents"] == {"highlights": True, "text": True}

    assert output.from_cache is False
    assert output.source_label == "LIVE EXA"
    assert len(output.results) == 1
    item = output.results[0]
    assert item.title == "Exa Python Docs"
    assert item.url == "https://docs.exa.ai/sdks/python-sdk-specification"
    assert item.source == "docs.exa.ai"
    assert item.published_date == "2025-05-01"
    assert item.author == "Exa Team"
    assert item.highlights == ["Use exa.search() with contents."]
    assert item.text == "Full documentation text for Exa Python SDK."


@pytest.mark.parametrize("search_type", ["auto", "neural", "keyword", "lite"])
def test_search_type_forwarding(tmp_path, search_type: str) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    engine.search("test query", search_type=search_type)
    assert fake_client.calls[0][1]["type"] == search_type


@pytest.mark.parametrize(
    ("highlights", "text", "expected_contents"),
    [
        (False, False, False),
        (True, False, {"highlights": True}),
        (False, True, {"text": True}),
        (True, True, {"highlights": True, "text": True}),
    ],
)
def test_contents_configuration_forwarding(
    tmp_path, highlights: bool, text: bool, expected_contents: Any
) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    output = engine.search("contents test", highlights=highlights, text=text)
    assert fake_client.calls[0][1]["contents"] == expected_contents
    if not text:
        assert output.results[0].text is None
    else:
        assert output.results[0].text is not None


def test_cache_hit_skips_second_api_call_and_no_cache_bypasses(tmp_path) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    first = engine.search("exa caching", num_results=3, highlights=True)
    second = engine.search("exa caching", num_results=3, highlights=True)
    bypassed = engine.search("exa caching", num_results=3, highlights=True, use_cache=False)

    assert first.from_cache is False
    assert first.source_label == "LIVE EXA"
    assert second.from_cache is True
    assert second.source_label == "CACHE"
    assert second.cached_at is not None
    assert bypassed.from_cache is False
    assert bypassed.source_label == "LIVE EXA"
    assert len(fake_client.calls) == 2


def test_different_parameters_bypass_previous_cache_entry(tmp_path) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    engine.search("query one", num_results=5, search_type="auto", highlights=False, text=False)
    engine.search("query one", num_results=10, search_type="auto", highlights=False, text=False)
    engine.search("query one", num_results=5, search_type="lite", highlights=False, text=False)
    engine.search("query one", num_results=5, search_type="auto", highlights=True, text=False)
    engine.search("query one", num_results=5, search_type="auto", highlights=False, text=True)
    engine.search(
        "query one",
        num_results=5,
        search_type="auto",
        include_domains=["arxiv.org"],
    )
    engine.search(
        "query one",
        num_results=5,
        search_type="auto",
        exclude_domains=["example.com"],
    )
    engine.search(
        "query one",
        num_results=5,
        search_type="auto",
        start_date="2025-01-01",
    )

    assert len(fake_client.calls) == 8


def test_missing_api_key_raises_configuration_error(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    engine = ExaSearchEngine(
        cache_path=tmp_path / ".cache" / "exa_cache.db",
        dotenv_path=tmp_path / ".env",
    )

    with pytest.raises(ConfigurationError, match="EXA_API_KEY"):
        engine.search("test query")


def test_loads_api_key_from_dotenv_file(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("EXA_API_KEY=dotenv-test-key\n", encoding="utf-8")

    key = se.load_api_key(dotenv_path=env_file)
    assert key == "dotenv-test-key"


@pytest.mark.parametrize("bad_query", ["", "   ", None])
def test_empty_query_raises_validation_error(tmp_path, bad_query: Any) -> None:
    engine = ExaSearchEngine(client=FakeExaClient(), cache_path=tmp_path / ".cache" / "exa_cache.db")
    with pytest.raises(ValidationError, match="query"):
        engine.search(bad_query)


@pytest.mark.parametrize("bad_date", ["2025-02-30", "01-15-2025", "2025/01/15", "not-a-date", ""])
def test_invalid_date_raises_validation_error(tmp_path, bad_date: str) -> None:
    engine = ExaSearchEngine(client=FakeExaClient(), cache_path=tmp_path / ".cache" / "exa_cache.db")
    with pytest.raises(ValidationError, match="start-date"):
        engine.search("valid query", start_date=bad_date)


@pytest.mark.parametrize("bad_count", [0, -1, True])
def test_invalid_num_results_raises_validation_error(tmp_path, bad_count: Any) -> None:
    engine = ExaSearchEngine(client=FakeExaClient(), cache_path=tmp_path / ".cache" / "exa_cache.db")
    with pytest.raises(ValidationError, match="num-results"):
        engine.search("valid query", num_results=bad_count)


def test_invalid_search_type_raises_validation_error(tmp_path) -> None:
    engine = ExaSearchEngine(client=FakeExaClient(), cache_path=tmp_path / ".cache" / "exa_cache.db")
    with pytest.raises(ValidationError, match="search type"):
        engine.search("valid query", search_type="invalid")


@pytest.mark.parametrize(
    "error",
    [
        ValueError("401 Unauthorized: secret-key-123 rejected"),
        ExaTimeoutError("timed out"),
        requests.ConnectionError("DNS resolution failed"),
    ],
)
def test_exa_api_and_network_exceptions_are_wrapped_and_redacted(tmp_path, error: Exception) -> None:
    fake_client = FakeExaClient(error=error)
    engine = ExaSearchEngine(
        api_key="secret-key-123",
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    with pytest.raises(SearchAPIError) as exc_info:
        engine.search("valid query")

    assert "secret-key-123" not in str(exc_info.value)


def test_unexpected_response_format_raises_search_api_error(tmp_path) -> None:
    fake_client = FakeExaClient(response={"unexpected": "payload"})
    engine = ExaSearchEngine(client=fake_client, cache_path=tmp_path / ".cache" / "exa_cache.db")

    with pytest.raises(SearchAPIError, match="Unexpected response format"):
        engine.search("valid query")


def test_formatting_json_markdown_text_handles_missing_fields(tmp_path) -> None:
    fake_client = FakeExaClient(
        response=FakeSearchResponse(
            results=[
                FakeResult(
                    title=None,
                    url="https://example.org/article",
                    published_date=None,
                    author=None,
                    highlights=None,
                    text=None,
                )
            ]
        )
    )
    engine = ExaSearchEngine(client=fake_client, cache_path=tmp_path / ".cache" / "exa_cache.db")
    output = engine.search("missing fields test")

    json_text = format_results(output, output_format="json")
    parsed = json.loads(json_text)
    assert parsed["source"] == "LIVE EXA"
    assert parsed["results"][0]["url"] == "https://example.org/article"
    assert parsed["results"][0]["source"] == "example.org"

    md_text = format_results(output, output_format="markdown")
    assert "# Search Results: missing fields test" in md_text
    assert "**Source:** LIVE EXA" in md_text
    assert "(Untitled)" in md_text

    plain_text = format_results(output, output_format="text")
    assert "Source: LIVE EXA" in plain_text
    assert "(Untitled)" in plain_text


def test_backwards_compatible_run_search(tmp_path, monkeypatch, capsys) -> None:
    fake_client = FakeExaClient()
    monkeypatch.setenv("EXA_API_KEY", "fake-key")
    monkeypatch.setattr(se, "create_exa_client", lambda api_key: fake_client)
    monkeypatch.chdir(tmp_path)

    output = se.run_search("legacy wrapper test", num_results=2, include_domains=["docs.python.org"])

    assert output.results[0].title == "Exa Python Docs"
    assert fake_client.calls[0][1]["contents"] == {"highlights": True}
    assert "Exa Python Docs" in capsys.readouterr().out


def test_preset_applies_defaults_and_allows_explicit_overrides(tmp_path) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    # Preset defaults applied
    output_preset = engine.search("transformer scaling", preset="research")
    assert output_preset.preset == "research"
    assert output_preset.search_type == "neural"
    assert output_preset.num_results == 10
    _, kwargs_preset = fake_client.calls[0]
    assert kwargs_preset["type"] == "neural"
    assert kwargs_preset["num_results"] == 10
    assert kwargs_preset["include_domains"] == ["arxiv.org", "nature.com", "semanticscholar.org"]
    assert kwargs_preset["exclude_domains"] == ["pinterest.com"]

    # Explicit overrides win over preset defaults (including global default values like auto/5)
    output_override = engine.search(
        "transformer scaling",
        preset="research",
        search_type="auto",
        num_results=5,
        include_domains=["openai.com"],
        exclude_domains=[],
        start_date="2025-02-01",
    )
    assert output_override.preset == "research"
    assert output_override.search_type == "auto"
    assert output_override.num_results == 5
    _, kwargs_override = fake_client.calls[1]
    assert kwargs_override["type"] == "auto"
    assert kwargs_override["num_results"] == 5
    assert kwargs_override["include_domains"] == ["openai.com"]
    assert "exclude_domains" not in kwargs_override
    assert kwargs_override["start_published_date"] == "2025-02-01"


def test_invalid_preset_raises_validation_error(tmp_path) -> None:
    engine = ExaSearchEngine(
        client=FakeExaClient(),
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )
    with pytest.raises(ValidationError, match="--preset"):
        engine.search("valid query", preset="unknown")


def test_distinct_presets_do_not_collide_in_cache(tmp_path) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    out_docs = engine.search("python asyncio", preset="docs")
    out_research = engine.search("python asyncio", preset="research")
    out_news = engine.search("python asyncio", preset="news")
    out_docs_cached = engine.search("python asyncio", preset="docs")

    assert out_docs.from_cache is False
    assert out_research.from_cache is False
    assert out_news.from_cache is False
    assert out_docs_cached.from_cache is True
    assert len(fake_client.calls) == 3


def test_end_date_and_text_max_chars_forwarding(tmp_path) -> None:
    fake_client = FakeExaClient()
    engine = ExaSearchEngine(
        client=fake_client,
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    engine.search(
        "bounded search",
        start_date="2025-01-01",
        end_date="2025-06-30",
        text=True,
        text_max_chars=1500,
    )

    _, kwargs = fake_client.calls[0]
    assert kwargs["start_published_date"] == "2025-01-01"
    assert kwargs["end_published_date"] == "2025-06-30"
    assert kwargs["contents"] == {"text": {"max_characters": 1500}}


def test_end_date_and_text_max_chars_validation(tmp_path) -> None:
    engine = ExaSearchEngine(
        client=FakeExaClient(),
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )

    with pytest.raises(ValidationError, match="--end-date"):
        engine.search("query", end_date="2025-99-99")

    with pytest.raises(ValidationError, match="Invalid date range"):
        engine.search("query", start_date="2025-06-01", end_date="2025-01-01")

    with pytest.raises(ValidationError, match="--text-max-chars"):
        engine.search("query", text=True, text_max_chars=0)

    with pytest.raises(ValidationError, match="--cache-ttl"):
        engine.search("query", cache_ttl=-1)



