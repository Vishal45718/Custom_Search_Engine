# Exa Search CLI

A production-ready, Exa-powered web search CLI and reusable Python search engine with local SQLite caching, structured output formats (`text`, `json`, `markdown`), domain/date filtering, and highlights/text extraction.

## Project Structure

```text
Custom_Search_Engine/
├── .env                 # Local secrets (gitignored, not committed)
├── .env.example         # Environment variable template
├── .gitignore           # Excludes .env, .cache/, .venv/, __pycache__/
├── README.md            # Documentation
├── requirements.txt     # Python dependencies
├── main.py              # argparse CLI entrypoint
├── search_engine.py     # Reusable search engine, validation, formatting
├── cache.py             # SQLite local query cache
└── tests/
    ├── __init__.py
    ├── test_cache.py
    ├── test_cli.py
    └── test_search_engine.py
```

## Prerequisites

- Python 3.10+ (tested on Python 3.14)
- An Exa API key from [Exa Dashboard](https://dashboard.exa.ai/)

## Installation

1. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration (`.env` Setup)

1. Copy `.env.example` to `.env` (if `.env` does not already exist):

```bash
cp .env.example .env
```

2. Add your Exa API key to `.env`:

```env
EXA_API_KEY=your_exa_api_key_here
```

`search_engine.py` calls `python-dotenv`'s `load_dotenv()` before reading `os.getenv("EXA_API_KEY")`. Never commit `.env` or print API keys in logs.

## CLI Usage

Show all options:

```bash
.venv/bin/python main.py --help
```

### Available Arguments

| Argument | Description | Default |
| --- | --- | --- |
| `query` | Positional search query string (required) | — |
| `--num-results` | Number of results to return (`>= 1`) | `5` |
| `--type` | Search type: `auto`, `neural`, `keyword`, `lite` | `auto` |
| `--include-domains` | Domains to include (comma-separated and/or repeatable) | none |
| `--exclude-domains` | Domains to exclude (comma-separated and/or repeatable) | none |
| `--start-date` | Filter results published on or after `YYYY-MM-DD` | none |
| `--format` | Output format: `text`, `json`, `markdown` | `text` |
| `--no-cache` | Bypass the local SQLite cache and query Exa live | `False` |
| `--highlights` | Request query-relevant highlights | `False` |
| `--text` | Request full page text excerpts | `False` |

### Search Examples

Basic search with highlights:

```bash
.venv/bin/python main.py "quantum error correction" --highlights
```

Specify search type and result count:

```bash
.venv/bin/python main.py "retrieval augmented generation" --type neural --num-results 10 --highlights
```

Request both highlights and text excerpts:

```bash
.venv/bin/python main.py "exa python sdk" --highlights --text
```

### Domain Filtering Examples

Comma-separated or repeatable flags are both supported:

```bash
.venv/bin/python main.py "python asyncio" --include-domains docs.python.org,peps.python.org
```

```bash
.venv/bin/python main.py "LLM evaluation" \
  --include-domains arxiv.org \
  --include-domains github.com \
  --exclude-domains reddit.com,pinterest.com
```

### Date Filtering Examples

Filter results published on or after an ISO date (`YYYY-MM-DD`):

```bash
.venv/bin/python main.py "AI reasoning models" --start-date 2025-01-01 --highlights
```

### JSON and Markdown Output Examples

Machine-readable JSON (safe to pipe into `jq` — no extra logs are printed to `stdout`):

```bash
.venv/bin/python main.py "vector databases" --format json --highlights | jq '.results[].url'
```

Structured Markdown:

```bash
.venv/bin/python main.py "transformer architecture" --format markdown --highlights > results.md
```

## SQLite Cache Behavior

- Cached responses are stored in `.cache/exa_cache.db` (created automatically on first run).
- Each cache key is a deterministic SHA-256 hash of:
  - `query`
  - `num_results`
  - `search_type`
  - canonicalized `include_domains` and `exclude_domains`
  - `start_date`
  - `highlights` and `text` flags
- Identical queries reuse the cached entry without consuming Exa API credits.
- Output clearly indicates whether results came from `CACHE` (with UTC timestamp) or `LIVE EXA`.
- API keys are never stored in cache tables.
- Corrupt cache rows are ignored and cleaned up automatically.

To bypass the cache and force a fresh Exa API request:

```bash
.venv/bin/python main.py "quantum error correction" --highlights --no-cache
```

## Running Tests

All tests use mocked/fake Exa clients and isolated temporary databases — no live Exa API credits are consumed:

```bash
.venv/bin/pytest -v
```

## SDK Notes & Limitations

- Built against `exa-py>=2.30.0` using `Exa.search(query, ...)` with `contents={"highlights": True, "text": True}` or `contents=False` when neither `--highlights` nor `--text` is specified (preventing `exa-py`'s default 10,000-character text download when only URLs/titles are needed).
- `type="lite"` uses Exa's low-latency reduced-parameter tier; advanced deep-search synthesis parameters (`system_prompt`, `output_schema`) are not used in this CLI.

## Troubleshooting

- **`Configuration error: EXA_API_KEY is missing`**: Ensure `.env` exists in the project root with `EXA_API_KEY=...` or export `EXA_API_KEY` in your shell.
- **`Validation error: Invalid --start-date`**: Use strict `YYYY-MM-DD` format (for example, `2025-01-15`).
- **`Search error: Exa API request failed`**: Check your API key validity, account credits, or network connectivity. Use `--no-cache` if retrying after resolving an upstream issue.

## Suggested Architecture for Adding a Web UI or API Later

Because `search_engine.py` (`ExaSearchEngine`, `SearchRequest`, `SearchOutput`, `format_results`) and `cache.py` (`SearchCache`) are completely decoupled from `argparse` and terminal I/O in `main.py`, you can expose the same engine over HTTP without duplicating logic:

1. Create `api.py` with **FastAPI** and a `/search` endpoint that calls `ExaSearchEngine().search(...)` directly and returns `SearchOutput` serialized as JSON.
2. Share a single `SearchCache` instance (or dependency-injected engine) across endpoints, optionally adding `/cache/clear` or health checks.
3. Build a lightweight frontend (React/Next.js or static HTML + HTMX/Tailwind) calling `/search` to render results, highlights, and `CACHE` vs `LIVE EXA` badges.
