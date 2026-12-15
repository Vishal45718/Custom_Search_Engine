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
    VALID_PRESETS,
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
        "--preset",
        choices=VALID_PRESETS,
        default=None,
        help="Apply a built-in search preset (docs, research, news). Explicit flags override preset defaults.",
    )
    parser.add_argument(
        "--num-results",
        type=int,
        default=None,
        help="Number of search results to return (default: 5, or preset default).",
    )
    parser.add_argument(
        "--type",
        dest="search_type",
        choices=VALID_SEARCH_TYPES,
        default=None,
        help="Exa search type (default: auto, or preset default).",
    )
    parser.add_argument(
        "--include-domains",
        action="append",
        default=None,
        metavar="DOMAINS",
        help="Include only results from these domains (comma-separated and/or repeatable).",
    )
    parser.add_argument(
        "--exclude-domains",
        action="append",
        default=None,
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
        "--end-date",
        default=None,
        metavar="YYYY-MM-DD",
        help="Include results published on or before this ISO date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=VALID_OUTPUT_FORMATS,
        default="text",
        help="Output format: text, json, or markdown (default: text).",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="output_file",
        default=None,
        metavar="PATH",
        help="Write formatted results to a file instead of stdout (creates parent directories).",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        default=False,
        help="Bypass the local SQLite cache and fetch live results from Exa.",
    )
    parser.add_argument(
        "--cache-ttl",
        type=int,
        default=None,
        metavar="SECONDS",
        help="Cache entry time-to-live in seconds (default: no expiration).",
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
    parser.add_argument(
        "--text-max-chars",
        type=int,
        default=None,
        metavar="N",
        help="Maximum characters per page when --text is enabled.",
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
        output_path: Path | None = None
        if args.output_file is not None:
            if not args.output_file.strip():
                raise ValidationError("Invalid --output path: path cannot be empty.")
            output_path = Path(args.output_file)
            if output_path.exists() and output_path.is_dir():
                raise ValidationError(
                    f"Invalid --output path '{output_path}': path points to a directory."
                )

        request = validate_search_request(
            query=args.query,
            num_results=args.num_results,
            search_type=args.search_type,
            include_domains=args.include_domains,
            exclude_domains=args.exclude_domains,
            start_date=args.start_date,
            end_date=args.end_date,
            highlights=args.highlights,
            text=args.text,
            text_max_chars=args.text_max_chars,
            use_cache=not args.no_cache,
            cache_ttl=args.cache_ttl,
            preset=args.preset,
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
            end_date=request.end_date,
            highlights=request.highlights,
            text=request.text,
            text_max_chars=request.text_max_chars,
            use_cache=request.use_cache,
            cache_ttl=request.cache_ttl,
            preset=request.preset,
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

    rendered = format_results(output, output_format=output_format)
    if output_path is not None:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            content = rendered if rendered.endswith("\n") else f"{rendered}\n"
            output_path.write_text(content, encoding="utf-8")
        except OSError as exc:
            print(
                f"Output error: Unable to write results to '{output_path}': {exc}",
                file=sys.stderr,
            )
            return 1
        print(f"Results written to {output_path}", file=sys.stderr)
        return 0

    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
