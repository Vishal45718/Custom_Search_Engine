"""Command-line interface for the Exa-powered search tool."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Sequence

from cache import DEFAULT_CACHE_PATH
from search_engine import (
    ConfigurationError,
    ExaSearchEngine,
    SearchAPIError,
    SearchEngineError,
    VALID_OUTPUT_FORMATS,
    VALID_SEARCH_TYPES,
    ValidationError,
    format_results,
    validate_output_format,
    validate_search_request,
)


def build_parser() -> argparse.ArgumentParser:
    """Build and configure the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="exa-search",
        description="Search the web using Exa with local SQLite caching.",
        epilog=(
            "Examples:\n"
            '  python main.py "quantum error correction" --highlights\n'
            '  python main.py "LLM agents" --type neural --num-results 10 --format json\n'
            '  python main.py "python 3.14" --include-domains docs.python.org,peps.python.org --start-date 2025-01-01\n'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "query",
        nargs="?",
        help="Search query string.",
    )
    parser.add_argument(
        "--num-results",
        type=int,
        default=5,
        help="Number of search results to return (default: 5).",
    )
    parser.add_argument(
        "--type",
        dest="search_type",
        choices=VALID_SEARCH_TYPES,
        default="auto",
        help="Exa search type (default: auto).",
    )
    parser.add_argument(
        "--include-domains",
        action="append",
        default=[],
        metavar="DOMAINS",
        help="Include only results from these domains (comma-separated and/or repeatable).",
    )
    parser.add_argument(
        "--exclude-domains",
        action="append",
        default=[],
        metavar="DOMAINS",
        help="Exclude results from these domains (comma-separated and/or repeatable).",
    )
    parser.add_argument(
        "--start-date",
        default=None,
        metavar="YYYY-MM-DD",
        help="Include results published on or after this ISO date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=VALID_OUTPUT_FORMATS,
        default="text",
        help="Output format: text, json, or markdown (default: text).",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        default=False,
        help="Bypass the local SQLite cache and fetch live results from Exa.",
    )
    parser.add_argument(
        "--highlights",
        action="store_true",
        default=False,
        help="Request query-relevant highlights from Exa.",
    )
    parser.add_argument(
        "--text",
        action="store_true",
        default=False,
        help="Request page text excerpts from Exa.",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    engine: ExaSearchEngine | None = None,
    cache_path: str | Path = DEFAULT_CACHE_PATH,
    dotenv_path: str | Path | None = None,
) -> int:
    """Execute the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        output_format = validate_output_format(args.output_format)
        request = validate_search_request(
            query=args.query,
            num_results=args.num_results,
            search_type=args.search_type,
            include_domains=args.include_domains,
            exclude_domains=args.exclude_domains,
            start_date=args.start_date,
            highlights=args.highlights,
            text=args.text,
            use_cache=not args.no_cache,
        )
    except ValidationError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        return 2

    active_engine = engine or ExaSearchEngine(
        cache_path=cache_path,
        dotenv_path=dotenv_path,
    )

    try:
        output = active_engine.search(
            request.query,
            num_results=request.num_results,
            search_type=request.search_type,
            include_domains=request.include_domains,
            exclude_domains=request.exclude_domains,
            start_date=request.start_date,
            highlights=request.highlights,
            text=request.text,
            use_cache=request.use_cache,
        )
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1
    except SearchAPIError as exc:
        print(f"Search error: {exc}", file=sys.stderr)
        return 1
    except SearchEngineError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(format_results(output, output_format=output_format))
    return 0


if __name__ == "__main__":
    sys.exit(main())
