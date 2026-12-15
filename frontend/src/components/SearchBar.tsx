import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowRight,
  BookOpen,
  Compass,
  FlaskConical,
  Loader2,
  Newspaper,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";
import type { PresetName, PresetOption } from "../types/search";

const EXAMPLE_QUERIES = [
  "sparse autoencoders interpretability research 2025",
  "Python 3.14 asyncio TaskGroup best practices",
  "quantum error correction surface codes milestone",
  "Exa neural vs keyword search architecture",
];

const PRESET_ICONS: Record<PresetName, typeof Compass> = {
  general: Compass,
  docs: BookOpen,
  research: FlaskConical,
  news: Newspaper,
};

interface SearchBarProps {
  query: string;
  onQueryChange: (next: string) => void;
  onSubmit: (overrideQuery?: string) => void;
  loading: boolean;
  presets: PresetOption[];
  selectedPreset: PresetName;
  onSelectPreset: (preset: PresetName) => void;
  filtersOpen: boolean;
  onToggleFilters: () => void;
  activeFilterCount: number;
}

export function SearchBar({
  query,
  onQueryChange,
  onSubmit,
  loading,
  presets,
  selectedPreset,
  onSelectPreset,
  filtersOpen,
  onToggleFilters,
  activeFilterCount,
}: SearchBarProps) {
  const [exampleIdx, setExampleIdx] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setExampleIdx((prev) => (prev + 1) % EXAMPLE_QUERIES.length);
    }, 4500);
    return () => window.clearInterval(id);
  }, []);

  const handleFormSubmit = (e: FormEvent) => {
    e.preventDefault();
    onSubmit();
  };

  const activeExample = EXAMPLE_QUERIES[exampleIdx];

  return (
    <section className="w-full max-w-3xl mx-auto mt-8 sm:mt-12 animate-enter">
      <div className="text-center mb-6 px-2">
        <h1 className="text-2xl sm:text-4xl font-semibold tracking-tight text-[#ffffff]">
          Search the live web with precision
        </h1>
        <p className="mt-2 text-sm sm:text-base font-normal" style={{ color: "var(--text-secondary)" }}>
          Neural, keyword, and preset search backed by local SQLite provenance.
        </p>
      </div>

      <form onSubmit={handleFormSubmit} className="w-full">
        <div className="pill-search-shell flex items-center gap-2.5 px-4 sm:px-5 py-2 sm:py-2.5">
          <Search className="w-4 h-4 sm:w-5 sm:h-5 shrink-0" style={{ color: "var(--accent-teal)" }} />
          <input
            type="text"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder={`Try "${activeExample}"`}
            aria-label="Search query"
            className="w-full bg-transparent outline-none text-sm sm:text-base font-normal placeholder:opacity-55"
            style={{ color: "var(--text-primary)" }}
          />
          {query && (
            <button
              type="button"
              onClick={() => onQueryChange("")}
              aria-label="Clear search query"
              className="p-1.5 rounded-full cursor-pointer transition-opacity opacity-70 hover:opacity-100"
              style={{ color: "var(--text-secondary)" }}
            >
              <X className="w-4 h-4" />
            </button>
          )}
          <div className="send-ring-wrap shrink-0">
            <button
              type="submit"
              disabled={loading}
              className="h-9 sm:h-10 px-4 sm:px-5 rounded-full font-medium text-xs sm:text-sm flex items-center gap-1.5 cursor-pointer disabled:opacity-60 transition-transform active:scale-[0.98]"
              style={{
                backgroundColor: "#141414",
                color: "#fafafa",
              }}
            >
              {loading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" style={{ color: "var(--accent-teal)" }} />
                  <span>Searching</span>
                </>
              ) : (
                <>
                  <span>Search</span>
                  <ArrowRight className="w-4 h-4" style={{ color: "var(--accent-amber)" }} />
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 px-1">
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Search presets">
          {presets.map((preset) => {
            const Icon = PRESET_ICONS[preset.name] ?? Compass;
            const isActive = selectedPreset === preset.name;
            return (
              <button
                key={preset.name}
                type="button"
                onClick={() => onSelectPreset(preset.name)}
                title={preset.description}
                className="px-3 py-1.5 rounded-full text-xs font-medium flex items-center gap-1.5 border cursor-pointer transition-all"
                style={{
                  backgroundColor: isActive ? "var(--bg-elevated)" : "var(--bg-surface)",
                  borderColor: isActive ? "var(--accent-teal-border)" : "var(--border-subtle)",
                  color: isActive ? "var(--accent-teal)" : "var(--text-secondary)",
                }}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{preset.label}</span>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          onClick={onToggleFilters}
          aria-expanded={filtersOpen}
          className="px-3.5 py-1.5 rounded-full text-xs font-medium flex items-center gap-1.5 border cursor-pointer transition-all"
          style={{
            backgroundColor: filtersOpen ? "var(--bg-elevated)" : "var(--bg-surface)",
            borderColor: filtersOpen ? "var(--accent-amber-border)" : "var(--border-subtle)",
            color: filtersOpen ? "var(--accent-amber)" : "var(--text-secondary)",
          }}
        >
          <SlidersHorizontal className="w-3.5 h-3.5" />
          <span>Advanced Filters</span>
          {activeFilterCount > 0 && (
            <span
              className="px-1.5 rounded-full text-[10px] font-semibold"
              style={{
                backgroundColor: "var(--accent-amber)",
                color: "#0c0c0c",
              }}
            >
              {activeFilterCount}
            </span>
          )}
        </button>
      </div>

      {!query.trim() && (
        <div className="mt-3.5 flex flex-wrap items-center justify-center gap-2 px-1">
          <span className="text-[11px] font-medium" style={{ color: "var(--text-muted)" }}>
            Try:
          </span>
          {EXAMPLE_QUERIES.slice(0, 3).map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                onQueryChange(sample);
                onSubmit(sample);
              }}
              className="text-[11px] px-2.5 py-1 rounded-full border cursor-pointer transition-colors truncate max-w-[230px]"
              style={{
                backgroundColor: "var(--bg-surface)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-secondary)",
              }}
            >
              {sample}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
