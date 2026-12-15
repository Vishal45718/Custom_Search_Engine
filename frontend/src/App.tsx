import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { executeSearch, fetchHealth, fetchPresets } from "./api/searchClient";
import { AdvancedFilters } from "./components/AdvancedFilters";
import { Header, type NavSection } from "./components/Header";
import { ProvenanceBar } from "./components/ProvenanceBar";
import { RecentSearches } from "./components/RecentSearches";
import { ResultCard } from "./components/ResultCard";
import { SearchBar } from "./components/SearchBar";
import { SettingsModal } from "./components/SettingsModal";
import {
  EmptyWelcomeState,
  ErrorBanner,
  LoadingSkeletons,
  ZeroResultsState,
} from "./components/States";
import type {
  FilterDraft,
  HealthStatus,
  PresetName,
  PresetOption,
  RecentSearchEntry,
  SearchResponsePayload,
  SearchSettings,
} from "./types/search";

const SETTINGS_STORAGE_KEY = "exa_search_settings_v1";
const RECENT_STORAGE_KEY = "exa_search_recent_v1";

const DEFAULT_SETTINGS: SearchSettings = {
  defaultSearchType: "auto",
  defaultNumResults: 5,
  defaultUseCache: true,
  cacheTtlSeconds: null,
};

const FALLBACK_PRESETS: PresetOption[] = [
  {
    name: "general",
    label: "General",
    description: "Balanced web search with default Exa auto routing.",
    search_type: "auto",
    num_results: 5,
    include_domains: [],
    exclude_domains: [],
    start_date: null,
  },
  {
    name: "docs",
    label: "Docs",
    description: "Technical documentation and official references.",
    search_type: "keyword",
    num_results: 5,
    include_domains: ["docs.python.org", "developer.mozilla.org", "readthedocs.io"],
    exclude_domains: [],
    start_date: null,
  },
  {
    name: "research",
    label: "Research",
    description: "Academic papers and scientific literature.",
    search_type: "neural",
    num_results: 10,
    include_domains: ["arxiv.org", "nature.com", "semanticscholar.org"],
    exclude_domains: ["pinterest.com"],
    start_date: null,
  },
  {
    name: "news",
    label: "News",
    description: "Recent news and technology reporting.",
    search_type: "auto",
    num_results: 8,
    include_domains: ["reuters.com", "apnews.com", "bbc.com", "techcrunch.com"],
    exclude_domains: ["reddit.com"],
    start_date: null,
  },
];

function loadInitialSettings(): SearchSettings {
  try {
    const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<SearchSettings>;
      return {
        defaultSearchType: parsed.defaultSearchType ?? DEFAULT_SETTINGS.defaultSearchType,
        defaultNumResults:
          typeof parsed.defaultNumResults === "number"
            ? Math.min(25, Math.max(1, parsed.defaultNumResults))
            : DEFAULT_SETTINGS.defaultNumResults,
        defaultUseCache:
          typeof parsed.defaultUseCache === "boolean"
            ? parsed.defaultUseCache
            : DEFAULT_SETTINGS.defaultUseCache,
        cacheTtlSeconds:
          typeof parsed.cacheTtlSeconds === "number" ? parsed.cacheTtlSeconds : null,
      };
    }
  } catch {
    // Ignore parse errors.
  }
  return DEFAULT_SETTINGS;
}

function loadRecentSearches(): RecentSearchEntry[] {
  try {
    const raw = localStorage.getItem(RECENT_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
    }
  } catch {
    // Ignore parse errors.
  }
  return [];
}

function splitDomains(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function makeFiltersForPreset(preset: PresetOption, settings: SearchSettings): FilterDraft {
  if (preset.name === "general") {
    return {
      searchType: settings.defaultSearchType,
      numResults: settings.defaultNumResults,
      includeDomainsText: "",
      excludeDomainsText: "",
      startDate: "",
      endDate: "",
      highlights: true,
      text: false,
      textMaxChars: "",
      useCache: settings.defaultUseCache,
    };
  }
  return {
    searchType: preset.search_type,
    numResults: preset.num_results,
    includeDomainsText: preset.include_domains.join(", "),
    excludeDomainsText: preset.exclude_domains.join(", "),
    startDate: preset.start_date ?? "",
    endDate: "",
    highlights: true,
    text: false,
    textMaxChars: "",
    useCache: settings.defaultUseCache,
  };
}

export function App() {
  const [settings, setSettings] = useState<SearchSettings>(loadInitialSettings);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [activeSection, setActiveSection] = useState<NavSection>("search");

  const [presets, setPresets] = useState<PresetOption[]>(FALLBACK_PRESETS);
  const [selectedPreset, setSelectedPreset] = useState<PresetName>("general");
  const [filters, setFilters] = useState<FilterDraft>(() =>
    makeFiltersForPreset(FALLBACK_PRESETS[0], loadInitialSettings())
  );
  const [filtersOpen, setFiltersOpen] = useState(false);

  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<SearchResponsePayload | null>(null);
  const [recent, setRecent] = useState<RecentSearchEntry[]>(loadRecentSearches);

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState(false);

  const searchRef = useRef<HTMLDivElement>(null);
  const resultsRef = useRef<HTMLDivElement>(null);
  const filtersRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", "dark");
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(settings));
    } catch {
      // Ignore storage errors.
    }
  }, [settings]);

  useEffect(() => {
    try {
      localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(recent));
    } catch {
      // Ignore storage errors.
    }
  }, [recent]);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((h) => {
        if (active) {
          setHealth(h);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (active) setHealthError(true);
      });

    fetchPresets()
      .then((list) => {
        if (active && list.length > 0) setPresets(list);
      })
      .catch(() => {
        // Keep FALLBACK_PRESETS when offline.
      });

    return () => {
      active = false;
    };
  }, []);

  const handleNavigate = useCallback((section: NavSection) => {
    if (section === "settings") {
      setSettingsOpen(true);
      return;
    }
    setActiveSection(section);
    if (section === "filters") {
      setFiltersOpen(true);
      window.setTimeout(() => {
        filtersRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }, 40);
      return;
    }
    if (section === "results") {
      resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    searchRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);

  const handleSelectPreset = useCallback(
    (name: PresetName) => {
      setSelectedPreset(name);
      const found = presets.find((p) => p.name === name) ?? FALLBACK_PRESETS[0];
      setFilters((prev) => ({
        ...makeFiltersForPreset(found, settings),
        highlights: prev.highlights,
        text: prev.text,
        textMaxChars: prev.textMaxChars,
      }));
    },
    [presets, settings]
  );

  const handleResetFilters = useCallback(() => {
    const found = presets.find((p) => p.name === selectedPreset) ?? FALLBACK_PRESETS[0];
    setFilters(makeFiltersForPreset(found, settings));
  }, [presets, selectedPreset, settings]);

  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (filters.includeDomainsText.trim()) count += 1;
    if (filters.excludeDomainsText.trim()) count += 1;
    if (filters.startDate) count += 1;
    if (filters.endDate) count += 1;
    if (filters.text) count += 1;
    if (!filters.useCache) count += 1;
    return count;
  }, [filters]);

  const runSearch = useCallback(
    async (overrideQuery?: string, overridePreset?: PresetName) => {
      const targetQuery = (overrideQuery ?? query).trim();
      const targetPreset = overridePreset ?? selectedPreset;

      if (!targetQuery) {
        setError("Please enter a search query before searching.");
        return;
      }

      setLoading(true);
      setError(null);
      setActiveSection("results");

      const parsedMaxChars =
        filters.text && filters.textMaxChars.trim()
          ? Number.parseInt(filters.textMaxChars.trim(), 10)
          : null;

      try {
        const result = await executeSearch({
          query: targetQuery,
          preset: targetPreset === "general" ? null : targetPreset,
          search_type: filters.searchType,
          num_results: filters.numResults,
          include_domains: splitDomains(filters.includeDomainsText),
          exclude_domains: splitDomains(filters.excludeDomainsText),
          start_date: filters.startDate || null,
          end_date: filters.endDate || null,
          highlights: filters.highlights,
          text: filters.text,
          text_max_chars:
            parsedMaxChars !== null && !Number.isNaN(parsedMaxChars) ? parsedMaxChars : null,
          use_cache: filters.useCache,
          cache_ttl: settings.cacheTtlSeconds,
        });

        setResponse(result);
        setRecent((prev) => {
          const filtered = prev.filter(
            (item) =>
              !(
                item.query.trim().toLowerCase() === targetQuery.toLowerCase() &&
                item.preset === targetPreset
              )
          );
          const nextEntry: RecentSearchEntry = {
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            query: targetQuery,
            preset: targetPreset,
            searchType: filters.searchType,
            timestamp: new Date().toISOString(),
          };
          return [nextEntry, ...filtered].slice(0, 8);
        });
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "An unexpected error occurred while searching.";
        setError(message);
      } finally {
        setLoading(false);
      }
    },
    [filters, query, selectedPreset, settings.cacheTtlSeconds]
  );

  const handleSelectRecent = useCallback(
    (entry: RecentSearchEntry) => {
      setQuery(entry.query);
      setSelectedPreset(entry.preset);
      const found = presets.find((p) => p.name === entry.preset) ?? FALLBACK_PRESETS[0];
      setFilters((prev) => ({
        ...makeFiltersForPreset(found, settings),
        searchType: entry.searchType,
        highlights: prev.highlights,
        text: prev.text,
      }));
      void runSearch(entry.query, entry.preset);
    },
    [presets, runSearch, settings]
  );

  return (
    <div className="min-h-screen flex flex-col">
      <Header
        activeSection={settingsOpen ? "settings" : activeSection}
        onNavigate={handleNavigate}
        selectedPreset={selectedPreset}
        hasResults={response !== null}
        health={health}
        healthError={healthError}
      />

      <main className="flex-1 w-full max-w-5xl mx-auto px-4 sm:px-6 pb-16">
        <div ref={searchRef}>
          <SearchBar
            query={query}
            onQueryChange={setQuery}
            onSubmit={(q) => void runSearch(q)}
            loading={loading}
            presets={presets}
            selectedPreset={selectedPreset}
            onSelectPreset={handleSelectPreset}
            filtersOpen={filtersOpen}
            onToggleFilters={() => setFiltersOpen((prev) => !prev)}
            activeFilterCount={activeFilterCount}
          />
        </div>

        <div ref={filtersRef}>
          <AdvancedFilters
            open={filtersOpen}
            filters={filters}
            onChange={setFilters}
            onReset={handleResetFilters}
          />
        </div>

        <RecentSearches
          items={recent}
          onSelect={handleSelectRecent}
          onRemove={(id) => setRecent((prev) => prev.filter((item) => item.id !== id))}
          onClear={() => setRecent([])}
        />

        <div ref={resultsRef} className="w-full max-w-3xl mx-auto mt-6">
          {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

          {loading ? (
            <LoadingSkeletons />
          ) : response ? (
            <div className="space-y-4">
              <ProvenanceBar data={response} />
              {response.results.length === 0 ? (
                <ZeroResultsState query={response.query} />
              ) : (
                <div className="space-y-4">
                  {response.results.map((item, idx) => (
                    <ResultCard key={`${item.url}-${idx}`} item={item} index={idx} />
                  ))}
                </div>
              )}
            </div>
          ) : (
            !error && <EmptyWelcomeState />
          )}
        </div>
      </main>

      <SettingsModal
        open={settingsOpen}
        settings={settings}
        onSave={setSettings}
        onClose={() => setSettingsOpen(false)}
      />
    </div>
  );
}

export default App;
