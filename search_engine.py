"""Reusable Exa-powered search engine module with validation, caching, and formatting."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Sequence
from urllib.parse import urlparse

from dotenv import load_dotenv
from exa_py import Exa, ExaTimeoutError
import httpx
import requests

from cache import (
    DEFAULT_CACHE_PATH,
    SearchCache,
    build_cache_params,
    compute_cache_key,
)


VALID_SEARCH_TYPES: tuple[str, ...] = ("auto", "neural", "keyword", "lite")
VALID_OUTPUT_FORMATS: tuple[str, ...] = ("text", "json", "markdown")
DEFAULT_NUM_RESULTS = 5
DEFAULT_SEARCH_TYPE = "auto"
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TEXT_EXCERPT_DISPLAY_LIMIT = 600


@dataclass(frozen=True)
class SearchPreset:
    """Default search configuration for a named preset."""

    name: str
    description: str
    search_type: str = DEFAULT_SEARCH_TYPE
    num_results: int = DEFAULT_NUM_RESULTS
    include_domains: tuple[str, ...] = ()
    exclude_domains: tuple[str, ...] = ()
    start_date: str | None = None


SEARCH_PRESETS: dict[str, SearchPreset] = {
    "docs": SearchPreset(
        name="docs",
        description="Technical documentation and official references.",
        search_type="keyword",
        num_results=5,
        include_domains=("docs.python.org", "developer.mozilla.org", "readthedocs.io"),
        exclude_domains=(),
        start_date=None,
    ),
    "research": SearchPreset(
        name="research",
        description="Academic papers and scientific literature.",
        search_type="neural",
        num_results=10,
        include_domains=("arxiv.org", "nature.com", "semanticscholar.org"),
        exclude_domains=("pinterest.com",),
        start_date=None,
    ),
    "news": SearchPreset(
        name="news",
        description="Recent news and technology reporting.",
        search_type="auto",
        num_results=8,
        include_domains=("reuters.com", "apnews.com", "bbc.com", "techcrunch.com"),
        exclude_domains=("reddit.com",),
        start_date=None,
    ),
}
VALID_PRESETS: tuple[str, ...] = tuple(SEARCH_PRESETS.keys())


class SearchEngineError(Exception):
    """Base exception for search engine failures."""


class ConfigurationError(SearchEngineError):
    """Raised when required configuration such as EXA_API_KEY is missing."""


class ValidationError(SearchEngineError):
    """Raised when search parameters fail validation."""


class SearchAPIError(SearchEngineError):
    """Raised when the Exa API request fails or returns an invalid payload."""


@dataclass(frozen=True)
class SearchRequest:
    """Validated search parameters."""

    query: str
    num_results: int = DEFAULT_NUM_RESULTS
    search_type: str = DEFAULT_SEARCH_TYPE
    include_domains: list[str] = field(default_factory=list)
    exclude_domains: list[str] = field(default_factory=list)
    start_date: str | None = None
    end_date: str | None = None
    highlights: bool = False
    text: bool = False
    text_max_chars: int | None = None
    use_cache: bool = True
    cache_ttl: int | None = None
    preset: str | None = None


@dataclass(frozen=True)
class SearchResultItem:
    """Normalized representation of a single search result."""

    title: str | None
    url: str
    source: str
    published_date: str | None = None
    author: str | None = None
    highlights: list[str] = field(default_factory=list)
    text: str | None = None


@dataclass(frozen=True)
class SearchOutput:
    """Complete search response with cache provenance metadata."""

    query: str
    search_type: str
    num_results: int
    from_cache: bool
    results: list[SearchResultItem]
    cached_at: str | None = None
    resolved_search_type: str | None = None
    request_id: str | None = None
    preset: str | None = None

    @property
    def source_label(self) -> str:
        """Return whether results came from CACHE or LIVE EXA."""
        return "CACHE" if self.from_cache else "LIVE EXA"


def _redact_secret(message: str, secret: str | None) -> str:
    """Ensure API key material is never leaked in error strings."""
    if secret and secret in message:
        return message.replace(secret, "[REDACTED]")
    return message


def load_api_key(dotenv_path: str | Path | None = None) -> str:
    """Load EXA_API_KEY from .env / environment and validate it is present."""
    load_dotenv(dotenv_path=dotenv_path)
    api_key = os.getenv("EXA_API_KEY")
    if not api_key or not api_key.strip():
        raise ConfigurationError(
            "EXA_API_KEY is missing. Create a .env file (see .env.example) with "
            "EXA_API_KEY=your_exa_api_key_here or export EXA_API_KEY in your shell."
        )
    return api_key.strip()


def create_exa_client(api_key: str) -> Exa:
    """Initialize an official Exa SDK client."""
    if not api_key or not api_key.strip():
        raise ConfigurationError("EXA_API_KEY is required to initialize Exa client.")
    return Exa(api_key=api_key.strip())


def validate_query(query: str | None) -> str:
    """Validate that the search query is a non-empty string."""
    if query is None or not isinstance(query, str) or not query.strip():
        raise ValidationError("Search query is required and cannot be empty.")
    return query.strip()


def validate_num_results(num_results: int) -> int:
    """Validate that num_results is a positive integer."""
    if isinstance(num_results, bool) or not isinstance(num_results, int) or num_results < 1:
        raise ValidationError(
            f"Invalid --num-results value '{num_results}'. Must be a positive integer (>= 1)."
        )
    return num_results


def validate_search_type(search_type: str) -> str:
    """Validate that search_type is one of the supported CLI/Exa search types."""
    if not isinstance(search_type, str) or search_type not in VALID_SEARCH_TYPES:
        choices = ", ".join(VALID_SEARCH_TYPES)
        raise ValidationError(
            f"Invalid search type '{search_type}'. Must be one of: {choices}."
        )
    return search_type


def parse_domain_list(domains: Sequence[str] | str | None, *, flag_name: str = "domains") -> list[str]:
    """Parse comma-separated and/or repeatable domain values into a clean list."""
    if domains is None:
        return []
    raw_entries = [domains] if isinstance(domains, str) else list(domains)
    parsed: list[str] = []
    seen: set[str] = set()
    for entry in raw_entries:
        if not isinstance(entry, str):
            raise ValidationError(f"Invalid domain value in {flag_name}: {entry!r}")
        for part in entry.split(","):
            domain = part.strip()
            if not domain:
                continue
            if any(ch.isspace() for ch in domain):
                raise ValidationError(
                    f"Invalid domain '{domain}' in {flag_name}: domains cannot contain whitespace."
                )
            key = domain.lower()
            if key not in seen:
                seen.add(key)
                parsed.append(domain)
    return parsed


def validate_iso_date(date_value: str | None, *, flag_name: str = "--start-date") -> str | None:
    """Validate an ISO YYYY-MM-DD date string."""
    if date_value is None:
        return None
    if not isinstance(date_value, str):
        raise ValidationError(f"Invalid {flag_name}. Expected ISO format YYYY-MM-DD.")
    cleaned = date_value.strip()
    if not _ISO_DATE_RE.fullmatch(cleaned):
        raise ValidationError(
            f"Invalid {flag_name} '{date_value}'. Expected ISO format YYYY-MM-DD (e.g., 2025-01-15)."
        )
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValidationError(
            f"Invalid {flag_name} '{date_value}': {exc}. Expected valid calendar date YYYY-MM-DD."
        ) from exc
    return cleaned


def validate_start_date(start_date: str | None) -> str | None:
    """Validate an ISO YYYY-MM-DD start date string."""
    return validate_iso_date(start_date, flag_name="--start-date")


def validate_text_max_chars(text_max_chars: int | None) -> int | None:
    """Validate optional max character limit for extracted text."""
    if text_max_chars is None:
        return None
    if isinstance(text_max_chars, bool) or not isinstance(text_max_chars, int) or text_max_chars < 1:
        raise ValidationError(
            f"Invalid --text-max-chars value '{text_max_chars}'. Must be a positive integer (>= 1)."
        )
    return text_max_chars


def validate_cache_ttl(cache_ttl: int | None) -> int | None:
    """Validate optional cache TTL in seconds."""
    if cache_ttl is None:
        return None
    if isinstance(cache_ttl, bool) or not isinstance(cache_ttl, int) or cache_ttl < 0:
        raise ValidationError(
            f"Invalid --cache-ttl value '{cache_ttl}'. Must be a non-negative integer in seconds."
        )
    return cache_ttl


def validate_output_format(output_format: str) -> str:
    """Validate the output format option."""
    if not isinstance(output_format, str) or output_format not in VALID_OUTPUT_FORMATS:
        choices = ", ".join(VALID_OUTPUT_FORMATS)
        raise ValidationError(
            f"Invalid output format '{output_format}'. Must be one of: {choices}."
        )
    return output_format


def validate_preset(preset: str | None) -> str | None:
    """Validate an optional search preset name."""
    if preset is None:
        return None
    if not isinstance(preset, str) or preset not in SEARCH_PRESETS:
        choices = ", ".join(VALID_PRESETS)
        raise ValidationError(
            f"Invalid --preset '{preset}'. Must be one of: {choices}."
        )
    return preset


def validate_search_request(
    *,
    query: str | None,
    num_results: int | None = None,
    search_type: str | None = None,
    include_domains: Sequence[str] | str | None = None,
    exclude_domains: Sequence[str] | str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    highlights: bool = False,
    text: bool = False,
    text_max_chars: int | None = None,
    use_cache: bool = True,
    cache_ttl: int | None = None,
    preset: str | None = None,
) -> SearchRequest:
    """Validate and normalize search parameters, applying preset defaults with explicit overrides."""
    validated_preset = validate_preset(preset)
    preset_cfg = SEARCH_PRESETS[validated_preset] if validated_preset else None

    resolved_num_results = (
        num_results
        if num_results is not None
        else (preset_cfg.num_results if preset_cfg else DEFAULT_NUM_RESULTS)
    )
    resolved_search_type = (
        search_type
        if search_type is not None
        else (preset_cfg.search_type if preset_cfg else DEFAULT_SEARCH_TYPE)
    )
    resolved_include_domains = (
        include_domains
        if include_domains is not None
        else (list(preset_cfg.include_domains) if preset_cfg else None)
    )
    resolved_exclude_domains = (
        exclude_domains
        if exclude_domains is not None
        else (list(preset_cfg.exclude_domains) if preset_cfg else None)
    )
    resolved_start_date = (
        start_date
        if start_date is not None
        else (preset_cfg.start_date if preset_cfg else None)
    )

    validated_start = validate_iso_date(resolved_start_date, flag_name="--start-date")
    validated_end = validate_iso_date(end_date, flag_name="--end-date")
    if validated_start and validated_end and validated_start > validated_end:
        raise ValidationError(
            f"Invalid date range: --start-date ({validated_start}) cannot be after --end-date ({validated_end})."
        )

    return SearchRequest(
        query=validate_query(query),
        num_results=validate_num_results(resolved_num_results),
        search_type=validate_search_type(resolved_search_type),
        include_domains=parse_domain_list(resolved_include_domains, flag_name="--include-domains"),
        exclude_domains=parse_domain_list(resolved_exclude_domains, flag_name="--exclude-domains"),
        start_date=validated_start,
        end_date=validated_end,
        highlights=bool(highlights),
        text=bool(text),
        text_max_chars=validate_text_max_chars(text_max_chars),
        use_cache=bool(use_cache),
        cache_ttl=validate_cache_ttl(cache_ttl),
        preset=validated_preset,
    )


def extract_domain(url: str | None) -> str:
    """Extract the network location (domain) from a URL safely."""
    if not url or not isinstance(url, str):
        return ""
    try:
        parsed = urlparse(url)
    except ValueError:
        return ""
    return parsed.netloc


def build_exa_search_kwargs(request: SearchRequest) -> dict[str, Any]:
    """Translate a validated SearchRequest into official Exa.search() keyword arguments.

    Notes on Exa SDK 2.x behavior:
    - Omitting `contents` causes Exa to default to full text (10k chars), so when
      neither highlights nor text is requested we explicitly pass `contents=False`.
    - `start_date` maps to `start_published_date` in ISO YYYY-MM-DD format.
    - `type="lite"` uses Exa's reduced-parameter fast tier; advanced synthesis options
      like `system_prompt` and `output_schema` are not used here.
    """
    kwargs: dict[str, Any] = {
        "num_results": request.num_results,
        "type": request.search_type,
    }
    if request.include_domains:
        kwargs["include_domains"] = list(request.include_domains)
    if request.exclude_domains:
        kwargs["exclude_domains"] = list(request.exclude_domains)
    if request.start_date:
        kwargs["start_published_date"] = request.start_date
    if request.end_date:
        kwargs["end_published_date"] = request.end_date

    contents: dict[str, Any] = {}
    if request.highlights:
        contents["highlights"] = True
    if request.text:
        contents["text"] = (
            {"max_characters": request.text_max_chars}
            if request.text_max_chars is not None
            else True
        )
    kwargs["contents"] = contents if contents else False
    return kwargs


def _get_field(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _normalize_item(item: Any, *, include_text: bool) -> SearchResultItem:
    if not isinstance(item, dict) and not hasattr(item, "url") and not hasattr(item, "title"):
        raise SearchAPIError("Unexpected response format from Exa API: invalid result item.")

    raw_url = _get_field(item, "url")
    url = str(raw_url).strip() if raw_url is not None else ""
    raw_title = _get_field(item, "title")
    title = str(raw_title).strip() if raw_title is not None and str(raw_title).strip() else None
    raw_pub = _get_field(item, "published_date")
    published_date = str(raw_pub).strip() if raw_pub is not None and str(raw_pub).strip() else None
    raw_author = _get_field(item, "author")
    author = str(raw_author).strip() if raw_author is not None and str(raw_author).strip() else None

    raw_highlights = _get_field(item, "highlights")
    highlights: list[str] = []
    if isinstance(raw_highlights, (list, tuple)):
        highlights = [str(h).strip() for h in raw_highlights if h is not None and str(h).strip()]
    elif raw_highlights is not None:
        raise SearchAPIError("Unexpected response format from Exa API: highlights must be a list.")

    text_value: str | None = None
    if include_text:
        raw_text = _get_field(item, "text")
        if raw_text is not None:
            text_value = str(raw_text).strip() or None

    return SearchResultItem(
        title=title,
        url=url,
        source=extract_domain(url),
        published_date=published_date,
        author=author,
        highlights=highlights,
        text=text_value,
    )


def normalize_exa_response(response: Any, *, include_text: bool) -> tuple[list[SearchResultItem], str | None, str | None]:
    """Validate and normalize an Exa SearchResponse or dict payload."""
    if response is None:
        raise SearchAPIError("Unexpected response format from Exa API: empty response.")

    raw_results = _get_field(response, "results")
    if raw_results is None or not isinstance(raw_results, (list, tuple)):
        raise SearchAPIError(
            "Unexpected response format from Exa API: missing or invalid 'results' list."
        )

    items = [_normalize_item(item, include_text=include_text) for item in raw_results]
    resolved_search_type = _get_field(response, "resolved_search_type")
    request_id = _get_field(response, "request_id")
    return (
        items,
        str(resolved_search_type) if resolved_search_type is not None else None,
        str(request_id) if request_id is not None else None,
    )


def _output_to_cache_payload(
    results: Sequence[SearchResultItem],
    resolved_search_type: str | None,
    request_id: str | None,
) -> dict[str, Any]:
    return {
        "results": [asdict(item) for item in results],
        "resolved_search_type": resolved_search_type,
        "request_id": request_id,
    }


def _cache_payload_to_items(payload: dict[str, Any], *, include_text: bool) -> tuple[list[SearchResultItem], str | None, str | None]:
    raw_results = payload.get("results", [])
    items = [_normalize_item(item, include_text=include_text) for item in raw_results]
    resolved = payload.get("resolved_search_type")
    request_id = payload.get("request_id")
    return items, resolved, request_id


class ExaSearchEngine:
    """High-level, CLI-independent Exa search engine with SQLite caching."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        client: Any | None = None,
        cache: SearchCache | None = None,
        cache_path: str | Path = DEFAULT_CACHE_PATH,
        dotenv_path: str | Path | None = None,
    ) -> None:
        self._explicit_api_key = api_key.strip() if isinstance(api_key, str) and api_key.strip() else None
        self._client = client
        self._cache = cache if cache is not None else SearchCache(cache_path)
        self._dotenv_path = dotenv_path

    def _resolve_client(self) -> tuple[Any, str | None]:
        if self._client is not None:
            return self._client, self._explicit_api_key
        api_key = self._explicit_api_key or load_api_key(dotenv_path=self._dotenv_path)
        self._client = create_exa_client(api_key)
        return self._client, api_key

    def search(
        self,
        query: str,
        *,
        num_results: int | None = None,
        search_type: str | None = None,
        include_domains: Sequence[str] | str | None = None,
        exclude_domains: Sequence[str] | str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        highlights: bool = False,
        text: bool = False,
        text_max_chars: int | None = None,
        use_cache: bool = True,
        cache_ttl: int | None = None,
        preset: str | None = None,
    ) -> SearchOutput:
        """Validate arguments, consult SQLite cache when enabled, and query Exa."""
        request = validate_search_request(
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
            use_cache=use_cache,
            cache_ttl=cache_ttl,
            preset=preset,
        )

        # Ensure API key / client configuration is valid before performing searches
        # unless a pre-built client was injected for testing.
        client, resolved_key = self._resolve_client()

        cache_params = build_cache_params(
            query=request.query,
            num_results=request.num_results,
            search_type=request.search_type,
            include_domains=request.include_domains,
            exclude_domains=request.exclude_domains,
            start_date=request.start_date,
            end_date=request.end_date,
            highlights=request.highlights,
            text=request.text,
            text_max_chars=request.text_max_chars,
            preset=request.preset,
        )
        cache_key = compute_cache_key(
            query=request.query,
            num_results=request.num_results,
            search_type=request.search_type,
            include_domains=request.include_domains,
            exclude_domains=request.exclude_domains,
            start_date=request.start_date,
            end_date=request.end_date,
            highlights=request.highlights,
            text=request.text,
            text_max_chars=request.text_max_chars,
            preset=request.preset,
        )

        if request.use_cache:
            cached = self._cache.get(cache_key, ttl_seconds=request.cache_ttl)
            if cached is not None:
                try:
                    items, resolved_type, req_id = _cache_payload_to_items(
                        cached.payload, include_text=request.text
                    )
                    return SearchOutput(
                        query=request.query,
                        search_type=request.search_type,
                        num_results=request.num_results,
                        from_cache=True,
                        cached_at=cached.created_at,
                        results=items,
                        resolved_search_type=resolved_type,
                        request_id=req_id,
                        preset=request.preset,
                    )
                except SearchAPIError:
                    # Corrupt cached payload; purge and fall back to live request.
                    self._cache.delete(cache_key)

        kwargs = build_exa_search_kwargs(request)
        try:
            raw_response = client.search(request.query, **kwargs)
        except ExaTimeoutError as exc:
            raise SearchAPIError(
                _redact_secret(f"Exa API request timed out: {exc}", resolved_key)
            ) from exc
        except (requests.RequestException, httpx.HTTPError, OSError) as exc:
            raise SearchAPIError(
                _redact_secret(f"Network error while querying Exa API: {exc}", resolved_key)
            ) from exc
        except SearchEngineError:
            raise
        except ValueError as exc:
            raise SearchAPIError(
                _redact_secret(f"Exa API request failed: {exc}", resolved_key)
            ) from exc
        except Exception as exc:
            raise SearchAPIError(
                _redact_secret(f"Unexpected error from Exa API: {exc}", resolved_key)
            ) from exc

        items, resolved_type, req_id = normalize_exa_response(
            raw_response, include_text=request.text
        )

        payload = _output_to_cache_payload(items, resolved_type, req_id)
        self._cache.set(
            cache_key,
            query=request.query,
            params=cache_params,
            payload=payload,
        )

        return SearchOutput(
            query=request.query,
            search_type=request.search_type,
            num_results=request.num_results,
            from_cache=False,
            cached_at=None,
            results=items,
            resolved_search_type=resolved_type,
            request_id=req_id,
            preset=request.preset,
        )


def _truncate_text(text: str, limit: int = _TEXT_EXCERPT_DISPLAY_LIMIT) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def format_results(output: SearchOutput, output_format: str = "text") -> str:
    """Format a SearchOutput into text, JSON, or Markdown."""
    fmt = validate_output_format(output_format)

    if fmt == "json":
        payload = {
            "query": output.query,
            "preset": output.preset,
            "search_type": output.search_type,
            "resolved_search_type": output.resolved_search_type,
            "num_results": output.num_results,
            "result_count": len(output.results),
            "source": output.source_label,
            "from_cache": output.from_cache,
            "cached_at": output.cached_at,
            "request_id": output.request_id,
            "results": [asdict(item) for item in output.results],
        }
        return json.dumps(payload, indent=2, ensure_ascii=False)

    if fmt == "markdown":
        lines = [
            f"# Search Results: {output.query}",
            "",
            f"- **Source:** {output.source_label}"
            + (f" (cached at `{output.cached_at}`)" if output.cached_at else ""),
            f"- **Search Type:** `{output.search_type}`",
            f"- **Results:** {len(output.results)}",
            "",
        ]
        if not output.results:
            lines.append("_No results found._")
            return "\n".join(lines)

        for idx, item in enumerate(output.results, start=1):
            title = item.title or "(Untitled)"
            heading = f"## {idx}. [{title}]({item.url})" if item.url else f"## {idx}. {title}"
            lines.append(heading)
            if item.source:
                lines.append(f"- **Source:** `{item.source}`")
            if item.published_date:
                lines.append(f"- **Published:** {item.published_date}")
            if item.author:
                lines.append(f"- **Author:** {item.author}")
            if item.highlights:
                lines.append("")
                lines.append("### Highlights")
                for highlight in item.highlights:
                    lines.append(f"- {highlight}")
            if item.text:
                lines.append("")
                lines.append("### Text Excerpt")
                lines.append("")
                lines.append(_truncate_text(item.text))
            lines.append("")
        return "\n".join(lines).rstrip()

    # Default: human-readable terminal text
    source_line = f"Source: {output.source_label}"
    if output.cached_at:
        source_line += f" (cached at {output.cached_at})"
    lines = [
        f"Query: {output.query}",
        f"{source_line} | Type: {output.search_type} | Results: {len(output.results)}",
        "-" * 72,
    ]
    if not output.results:
        lines.append("No results found.")
        return "\n".join(lines)

    for idx, item in enumerate(output.results, start=1):
        title = item.title or "(Untitled)"
        lines.append(f"{idx}. {title}")
        lines.append(f"   URL: {item.url or 'N/A'}")
        if item.source:
            lines.append(f"   Source: {item.source}")
        if item.published_date:
            lines.append(f"   Published: {item.published_date}")
        if item.author:
            lines.append(f"   Author: {item.author}")
        if item.highlights:
            lines.append("   Highlights:")
            for highlight in item.highlights:
                lines.append(f"   - {highlight}")
        if item.text:
            lines.append(f"   Text: {_truncate_text(item.text)}")
        lines.append("")
    return "\n".join(lines).rstrip()


def run_search(
    query: str,
    num_results: int = 5,
    search_type: str = "auto",
    include_domains: Sequence[str] | str | None = None,
    exclude_domains: Sequence[str] | str | None = None,
    start_date: str | None = None,
    highlights: bool = True,
    text: bool = False,
    output_format: str = "text",
    use_cache: bool = True,
) -> SearchOutput:
    """Convenience entry point preserving backwards compatibility with the original API."""
    engine = ExaSearchEngine()
    try:
        output = engine.search(
            query,
            num_results=num_results,
            search_type=search_type,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            start_date=start_date,
            highlights=highlights,
            text=text,
            use_cache=use_cache,
        )
    except SearchEngineError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(format_results(output, output_format=output_format))
    return output


if __name__ == "__main__":
    user_query = input("Search query: ").strip()
    if user_query:
        run_search(user_query)
