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
├── api.py               # FastAPI HTTP server exposing ExaSearchEngine
├── search_engine.py     # Reusable search engine, validation, formatting
├── cache.py             # SQLite local query cache
├── frontend/            # React + TypeScript + Vite + Tailwind Web UI
└── tests/
    ├── __init__.py
    ├── test_api.py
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
| `--preset` | Built-in search preset: `docs`, `research`, `news` | none |
| `--num-results` | Number of results to return (`>= 1`) | `5` (or preset) |
| `--type` | Search type: `auto`, `neural`, `keyword`, `lite` | `auto` (or preset) |
| `--include-domains` | Domains to include (comma-separated and/or repeatable) | none (or preset) |
| `--exclude-domains` | Domains to exclude (comma-separated and/or repeatable) | none (or preset) |
| `--start-date` | Filter results published on or after `YYYY-MM-DD` | none |
| `--end-date` | Filter results published on or before `YYYY-MM-DD` | none |
| `--format` | Output format: `text`, `json`, `markdown` | `text` |
| `-o`, `--output` | Write formatted results to a file (creates parent dirs) | none (`stdout`) |
| `--no-cache` | Bypass the local SQLite cache and query Exa live | `False` |
| `--cache-ttl` | Cache entry time-to-live in seconds | none (no expiration) |
| `--highlights` | Request query-relevant highlights | `False` |
| `--text` | Request full page text excerpts | `False` |
| `--text-max-chars` | Maximum characters per page when `--text` is enabled | none |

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

Filter results published within an ISO date range (`YYYY-MM-DD`):

```bash
.venv/bin/python main.py "AI reasoning models" --start-date 2025-01-01 --end-date 2025-12-31 --highlights
```

### Preset Examples

Built-in presets apply curated defaults that can be overridden by any explicit CLI flag:

- `docs`: `keyword` search across `docs.python.org`, `developer.mozilla.org`, `readthedocs.io` (`5` results)
- `research`: `neural` search across `arxiv.org`, `nature.com`, `semanticscholar.org`, excluding `pinterest.com` (`10` results)
- `news`: `auto` search across `reuters.com`, `apnews.com`, `bbc.com`, `techcrunch.com`, excluding `reddit.com` (`8` results)

```bash
# Use the research preset as-is
.venv/bin/python main.py "sparse autoencoders" --preset research --highlights

# Override the preset's search type and result count
.venv/bin/python main.py "asyncio TaskGroup" --preset docs --type auto --num-results 3 --highlights
```

### JSON, Markdown, and File Export (`--output` / `-o`)

Machine-readable JSON (safe to pipe into `jq` — no extra logs are printed to `stdout`):

```bash
.venv/bin/python main.py "vector databases" --format json --highlights | jq '.results[].url'
```

Export directly to a file (parent directories are created automatically):

```bash
.venv/bin/python main.py "transformer architecture" --preset research --format markdown --highlights -o reports/transformers.md
.venv/bin/python main.py "AI agents" --format json --highlights --output exports/agents.json
```

## SQLite Cache Behavior

- Cached responses are stored in `.cache/exa_cache.db` (created automatically on first run).
- Each cache key is a deterministic SHA-256 hash of:
  - `query`
  - `num_results`
  - `search_type`
  - canonicalized `include_domains` and `exclude_domains`
  - `start_date` and `end_date`
  - `highlights`, `text`, and `text_max_chars`
  - `preset` (if set, alongside all resolved parameters so different presets never collide)
- Identical queries reuse the cached entry without consuming Exa API credits.
- Output clearly indicates whether results came from `CACHE` (with UTC timestamp) or `LIVE EXA`.
- API keys are never stored in cache tables.
- Corrupt cache rows are ignored and cleaned up automatically.

To bypass the cache and force a fresh Exa API request:

```bash
.venv/bin/python main.py "quantum error correction" --highlights --no-cache
```

## Web UI & FastAPI Server

You can run the full web interface backed by FastAPI (`api.py`) and React (`frontend/`):

1. Start the FastAPI backend server (loads `.env` on the server):

```bash
.venv/bin/uvicorn api:app --reload --port 8000
```

2. In a second terminal, install frontend dependencies (first time only) and start the Vite dev server:

```bash
cd frontend
npm install
npm run dev
```

3. Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

### Production Frontend Build

```bash
cd frontend
npm run build
```

## Deployment (Hosted Backend + GitHub Pages)

1. **Backend (Render / Railway):** Deploy the Python app with start command `uvicorn api:app --host 0.0.0.0 --port $PORT`, set `EXA_API_KEY` in environment variables, and optionally set `CORS_ORIGINS` (comma-separated) if using a custom frontend domain (`https://vishal45718.github.io` is already allowed by default).
2. **Frontend (GitHub Pages):** In repository **Settings → Pages**, set Source to **GitHub Actions**. In **Settings → Secrets and variables → Actions → Variables**, add `VITE_API_BASE_URL` pointing to your hosted backend URL (e.g. `https://your-api.onrender.com`). Pushing to `main` triggers [deploy-pages.yml](.github/workflows/deploy-pages.yml).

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

## Implemented Web UI & API Architecture

`api.py` wraps `ExaSearchEngine` (`search_engine.py`) and `SearchCache` (`cache.py`) with `GET /api/health`, `GET /api/presets`, and `POST /api/search`, while `frontend/` provides a modular React + TypeScript UI (`src/api/searchClient.ts`, `src/types/search.ts`, `src/components/`) ready for authentication, usage quotas, or billing layers.
