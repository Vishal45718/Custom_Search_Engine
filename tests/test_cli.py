"""CLI tests for main.py using mocked Exa clients."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any

import pytest

import main as cli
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
    request_id: str = "req_cli"


class MockExaClient:
    def __init__(self, response: FakeResponse | None = None, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.response = response or FakeResponse(
            results=[
                FakeResult(
                    title="CLI Result",
                    url="https://arxiv.org/abs/2501.00001",
                    published_date="2025-01-10",
                    author="Jane Doe",
                    highlights=["Important highlight sentence."],
                    text="Body text excerpt.",
                )
            ]
        )
        self.error = error

    def search(self, query: str, **kwargs: Any) -> FakeResponse:
        self.calls.append((query, kwargs))
        if self.error is not None:
            raise self.error
        return self.response


def test_cli_json_output_is_valid_and_clean(tmp_path, capsys) -> None:
    client = MockExaClient()
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")

    exit_code = cli.main(
        [
            "AI agents",
            "--num-results",
            "3",
            "--type",
            "keyword",
            "--include-domains",
            "arxiv.org,github.com",
            "--include-domains",
            "docs.python.org",
            "--exclude-domains",
            "reddit.com",
            "--start-date",
            "2025-01-01",
            "--highlights",
            "--text",
            "--format",
            "json",
        ],
        engine=engine,
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""

    data = json.loads(captured.out)
    assert data["query"] == "AI agents"
    assert data["source"] == "LIVE EXA"
    assert data["from_cache"] is False
    assert data["results"][0]["title"] == "CLI Result"
    assert data["results"][0]["highlights"] == ["Important highlight sentence."]
    assert data["results"][0]["text"] == "Body text excerpt."

    _, kwargs = client.calls[0]
    assert kwargs["num_results"] == 3
    assert kwargs["type"] == "keyword"
    assert kwargs["include_domains"] == ["arxiv.org", "github.com", "docs.python.org"]
    assert kwargs["exclude_domains"] == ["reddit.com"]
    assert kwargs["start_published_date"] == "2025-01-01"
    assert kwargs["contents"] == {"highlights": True, "text": True}


def test_cli_markdown_output_and_cache_indicator(tmp_path, capsys) -> None:
    client = MockExaClient()
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")

    code1 = cli.main(["AI agents", "--highlights", "--format", "markdown"], engine=engine)
    out1 = capsys.readouterr().out
    assert code1 == 0
    assert "# Search Results: AI agents" in out1
    assert "**Source:** LIVE EXA" in out1
    assert "## 1. [CLI Result](https://arxiv.org/abs/2501.00001)" in out1
    assert "- Important highlight sentence." in out1

    code2 = cli.main(["AI agents", "--highlights", "--format", "markdown"], engine=engine)
    out2 = capsys.readouterr().out
    assert code2 == 0
    assert "**Source:** CACHE" in out2
    assert len(client.calls) == 1

    code3 = cli.main(
        ["AI agents", "--highlights", "--no-cache", "--format", "markdown"],
        engine=engine,
    )
    out3 = capsys.readouterr().out
    assert code3 == 0
    assert "**Source:** LIVE EXA" in out3
    assert len(client.calls) == 2


def test_cli_missing_query_returns_error(tmp_path, capsys) -> None:
    code = cli.main([], cache_path=tmp_path / ".cache" / "exa_cache.db")
    captured = capsys.readouterr()
    assert code == 2
    assert "Search query is required" in captured.err


def test_cli_invalid_date_returns_error(tmp_path, capsys) -> None:
    code = cli.main(
        ["valid query", "--start-date", "2025-13-45"],
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "Invalid --start-date" in captured.err


def test_cli_invalid_num_results_returns_error(tmp_path, capsys) -> None:
    code = cli.main(
        ["valid query", "--num-results", "0"],
        cache_path=tmp_path / ".cache" / "exa_cache.db",
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "Invalid --num-results" in captured.err


def test_cli_invalid_search_type_exits_nonzero(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["valid query", "--type", "bogus"])
    assert exc_info.value.code == 2
    assert "invalid choice: 'bogus'" in capsys.readouterr().err


def test_cli_missing_api_key_returns_helpful_error(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    code = cli.main(
        ["valid query"],
        cache_path=tmp_path / ".cache" / "exa_cache.db",
        dotenv_path=tmp_path / ".env",
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "EXA_API_KEY is missing" in captured.err


def test_cli_api_exception_returns_error(tmp_path, capsys) -> None:
    client = MockExaClient(error=ValueError("500 Internal Server Error"))
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")

    code = cli.main(["valid query"], engine=engine)
    captured = capsys.readouterr()
    assert code == 1
    assert "Search error:" in captured.err


def test_cli_preset_and_explicit_flag_overrides(tmp_path, capsys) -> None:
    client = MockExaClient()
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")

    code = cli.main(
        [
            "python typing",
            "--preset",
            "docs",
            "--type",
            "auto",
            "--num-results",
            "3",
            "--format",
            "json",
        ],
        engine=engine,
    )
    captured = capsys.readouterr()
    assert code == 0
    payload = json.loads(captured.out)
    assert payload["preset"] == "docs"
    assert payload["search_type"] == "auto"
    assert payload["num_results"] == 3

    _, kwargs = client.calls[0]
    assert kwargs["type"] == "auto"
    assert kwargs["num_results"] == 3
    assert kwargs["include_domains"] == ["docs.python.org", "developer.mozilla.org", "readthedocs.io"]


def test_cli_output_writes_file_and_creates_parent_dirs(tmp_path, capsys) -> None:
    client = MockExaClient()
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")
    out_file = tmp_path / "nested" / "exports" / "results.json"

    code = cli.main(
        ["AI agents", "--highlights", "--format", "json", "-o", str(out_file)],
        engine=engine,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == ""
    assert "Results written to" in captured.err
    assert out_file.is_file()

    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    assert parsed["query"] == "AI agents"
    assert parsed["results"][0]["title"] == "CLI Result"


def test_cli_output_markdown_export(tmp_path, capsys) -> None:
    client = MockExaClient()
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")
    out_file = tmp_path / "report.md"

    code = cli.main(
        ["AI agents", "--preset", "news", "--format", "markdown", "--output", str(out_file)],
        engine=engine,
    )
    assert code == 0
    content = out_file.read_text(encoding="utf-8")
    assert "# Search Results: AI agents" in content
    assert "## 1. [CLI Result]" in content


def test_cli_output_rejects_directory_and_unwritable_path(tmp_path, monkeypatch, capsys) -> None:
    client = MockExaClient()
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")

    # Existing directory
    code_dir = cli.main(["AI agents", "--output", str(tmp_path)], engine=engine)
    assert code_dir == 2
    assert "points to a directory" in capsys.readouterr().err
    assert len(client.calls) == 0

    # Empty path
    code_empty = cli.main(["AI agents", "--output", "   "], engine=engine)
    assert code_empty == 2
    assert "cannot be empty" in capsys.readouterr().err

    # Unwritable path (simulated OSError on write_text)
    target = tmp_path / "blocked.txt"

    def raise_perm(*args, **kwargs):
        raise PermissionError("Permission denied")

    monkeypatch.setattr("pathlib.Path.write_text", raise_perm)
    code_unwritable = cli.main(["AI agents", "--output", str(target)], engine=engine)
    assert code_unwritable == 1
    assert "Unable to write results" in capsys.readouterr().err


def test_cli_end_date_text_max_chars_and_cache_ttl(tmp_path, capsys) -> None:
    client = MockExaClient()
    engine = ExaSearchEngine(client=client, cache_path=tmp_path / ".cache" / "exa_cache.db")

    code1 = cli.main(
        [
            "AI agents",
            "--start-date",
            "2025-01-01",
            "--end-date",
            "2025-12-31",
            "--text",
            "--text-max-chars",
            "800",
            "--cache-ttl",
            "0",
            "--format",
            "json",
        ],
        engine=engine,
    )
    assert code1 == 0
    _, kwargs = client.calls[0]
    assert kwargs["start_published_date"] == "2025-01-01"
    assert kwargs["end_published_date"] == "2025-12-31"
    assert kwargs["contents"] == {"text": {"max_characters": 800}}

    # TTL=0 forces immediate expiry on second call
    code2 = cli.main(
        [
            "AI agents",
            "--start-date",
            "2025-01-01",
            "--end-date",
            "2025-12-31",
            "--text",
            "--text-max-chars",
            "800",
            "--cache-ttl",
            "0",
            "--format",
            "json",
        ],
        engine=engine,
    )
    assert code2 == 0
    assert len(client.calls) == 2


def test_readme_documents_all_cli_flags() -> None:
    from pathlib import Path

    readme = Path("README.md").read_text(encoding="utf-8")
    parser = cli.build_parser()
    for action in parser._actions:
        for opt in action.option_strings:
            if opt in ("-h", "--help"):
                continue
            assert opt in readme, f"CLI flag {opt} is missing from README.md"


