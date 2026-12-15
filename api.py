"""FastAPI backend layer exposing ExaSearchEngine over HTTP."""

from __future__ import annotations

from dataclasses import asdict
import os
from typing import Literal, Union

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cache import DEFAULT_CACHE_PATH
from search_engine import (
    ConfigurationError,
    DEFAULT_NUM_RESULTS,
    DEFAULT_SEARCH_TYPE,
    ExaSearchEngine,
    SEARCH_PRESETS,
    SearchAPIError,
    SearchEngineError,
    SearchOutput,
    VALID_PRESETS,
    ValidationError,
    load_api_key,
)


ALLOWED_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "https://vishal45718.github.io",
)


def _resolve_cors_origins() -> list[str]:
    origins = list(ALLOWED_CORS_ORIGINS)
    extra = os.getenv("CORS_ORIGINS", "")
    for item in extra.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned not in origins:
            origins.append(cleaned)
    return origins


class SearchApiRequest(BaseModel):
    """JSON payload accepted by POST /api/search."""

    query: str
    preset: Literal["general", "docs", "research", "news"] | None = None
    search_type: Literal["auto", "neural", "keyword", "lite"] | None = None
    num_results: int | None = Field(default=None, ge=1, le=25)
    include_domains: Union[list[str], str, None] = None
    exclude_domains: Union[list[str], str, None] = None
    start_date: str | None = None
    end_date: str | None = None
    highlights: bool = False
    text: bool = False
    text_max_chars: int | None = Field(default=None, ge=1)
    use_cache: bool = True
    cache_ttl: int | None = Field(default=None, ge=0)


class SearchResultItemResponse(BaseModel):
    """Normalized search result returned by POST /api/search."""

    title: str | None = None
    url: str
    source: str
    published_date: str | None = None
    author: str | None = None
    highlights: list[str] = Field(default_factory=list)
    text: str | None = None


class SearchApiResponse(BaseModel):
    """Structured search response with cache provenance metadata."""

    query: str
    preset: str | None = None
    search_type: str
    resolved_search_type: str | None = None
    num_results: int
    result_count: int
    source: Literal["LIVE EXA", "CACHE"]
    from_cache: bool
    cached_at: str | None = None
    request_id: str | None = None
    results: list[SearchResultItemResponse]


class PresetInfo(BaseModel):
    """Preset metadata exposed by GET /api/presets."""

    name: str
    label: str
    description: str
    search_type: str
    num_results: int
    include_domains: list[str]
    exclude_domains: list[str]
    start_date: str | None = None


class HealthResponse(BaseModel):
    """Backend health status."""

    status: Literal["ok"]
    api_key_configured: bool
    cache_db_path: str
    presets: list[str]


def get_engine(request: Request) -> ExaSearchEngine:
    """FastAPI dependency that returns the shared or injected ExaSearchEngine."""
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        engine = ExaSearchEngine()
        request.app.state.engine = engine
    return engine


def _to_api_response(output: SearchOutput) -> SearchApiResponse:
    return SearchApiResponse(
        query=output.query,
        preset=output.preset,
        search_type=output.search_type,
        resolved_search_type=output.resolved_search_type,
        num_results=output.num_results,
        result_count=len(output.results),
        source="CACHE" if output.from_cache else "LIVE EXA",
        from_cache=output.from_cache,
        cached_at=output.cached_at,
        request_id=output.request_id,
        results=[SearchResultItemResponse(**asdict(item)) for item in output.results],
    )


def create_app(engine: ExaSearchEngine | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    application = FastAPI(
        title="Exa Search Engine API",
        description="Production API layer over ExaSearchEngine and SQLite query cache.",
        version="1.0.0",
    )
    application.state.engine = engine

    application.add_middleware(
        CORSMiddleware,
        allow_origins=_resolve_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @application.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        active_engine = getattr(application.state, "engine", None)
        dotenv_path = active_engine._dotenv_path if active_engine is not None else None
        try:
            if active_engine is not None and active_engine._explicit_api_key:
                api_key_configured = True
            else:
                load_api_key(dotenv_path=dotenv_path)
                api_key_configured = True
        except ConfigurationError:
            api_key_configured = False

        cache_path = (
            str(active_engine._cache.db_path)
            if active_engine is not None
            else str(DEFAULT_CACHE_PATH)
        )
        return HealthResponse(
            status="ok",
            api_key_configured=api_key_configured,
            cache_db_path=cache_path,
            presets=["general", *VALID_PRESETS],
        )

    @application.get("/api/presets", response_model=list[PresetInfo])
    def list_presets() -> list[PresetInfo]:
        presets = [
            PresetInfo(
                name="general",
                label="General",
                description="Balanced web search with default Exa auto routing.",
                search_type=DEFAULT_SEARCH_TYPE,
                num_results=DEFAULT_NUM_RESULTS,
                include_domains=[],
                exclude_domains=[],
                start_date=None,
            )
        ]
        for key in VALID_PRESETS:
            cfg = SEARCH_PRESETS[key]
            presets.append(
                PresetInfo(
                    name=cfg.name,
                    label=cfg.name.capitalize(),
                    description=cfg.description,
                    search_type=cfg.search_type,
                    num_results=cfg.num_results,
                    include_domains=list(cfg.include_domains),
                    exclude_domains=list(cfg.exclude_domains),
                    start_date=cfg.start_date,
                )
            )
        return presets

    @application.post("/api/search", response_model=SearchApiResponse)
    def search(
        payload: SearchApiRequest,
        active_engine: ExaSearchEngine = Depends(get_engine),
    ) -> SearchApiResponse:
        resolved_preset = None if payload.preset in (None, "general") else payload.preset
        try:
            output = active_engine.search(
                payload.query,
                num_results=payload.num_results,
                search_type=payload.search_type,
                include_domains=payload.include_domains,
                exclude_domains=payload.exclude_domains,
                start_date=payload.start_date,
                end_date=payload.end_date,
                highlights=payload.highlights,
                text=payload.text,
                text_max_chars=payload.text_max_chars,
                use_cache=payload.use_cache,
                cache_ttl=payload.cache_ttl,
                preset=resolved_preset,
            )
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except SearchAPIError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except SearchEngineError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        return _to_api_response(output)

    return application


app = create_app()
