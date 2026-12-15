import { RotateCcw } from "lucide-react";
import type { FilterDraft, SearchType } from "../types/search";

interface AdvancedFiltersProps {
  open: boolean;
  filters: FilterDraft;
  onChange: (next: FilterDraft) => void;
  onReset: () => void;
}

const SEARCH_TYPES: { value: SearchType; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "neural", label: "Neural" },
  { value: "keyword", label: "Keyword" },
  { value: "lite", label: "Lite" },
];

export function AdvancedFilters({ open, filters, onChange, onReset }: AdvancedFiltersProps) {
  if (!open) return null;

  const update = <K extends keyof FilterDraft>(key: K, value: FilterDraft[K]) => {
    onChange({ ...filters, [key]: value });
  };

  return (
    <section
      aria-label="Advanced search filters"
      className="w-full max-w-3xl mx-auto mt-4 craft-card p-5 sm:p-6 animate-enter"
    >
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-sm font-bold tracking-tight">Advanced Filters &amp; Extraction</h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
            Explicit filter settings override preset defaults for this search.
          </p>
        </div>
        <button
          type="button"
          onClick={onReset}
          className="text-xs font-semibold px-3 py-1.5 rounded-full border flex items-center gap-1.5 cursor-pointer"
          style={{
            backgroundColor: "var(--bg-elevated)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-secondary)",
          }}
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span>Reset</span>
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <label className="block">
          <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
            Search Type
          </span>
          <select
            value={filters.searchType}
            onChange={(e) => update("searchType", e.target.value as SearchType)}
            className="w-full h-10 px-3 rounded-xl text-sm border outline-none"
            style={{
              backgroundColor: "var(--bg-elevated)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-primary)",
            }}
          >
            {SEARCH_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </label>

        <label className="block">
          <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
            Result Count (1–25)
          </span>
          <input
            type="number"
            min={1}
            max={25}
            value={filters.numResults}
            onChange={(e) => {
              const parsed = Number.parseInt(e.target.value, 10);
              update("numResults", Number.isNaN(parsed) ? 1 : Math.min(25, Math.max(1, parsed)));
            }}
            className="w-full h-10 px-3 rounded-xl text-sm border outline-none"
            style={{
              backgroundColor: "var(--bg-elevated)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-primary)",
            }}
          />
        </label>

        <label className="block">
          <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
            Max Text Chars (optional)
          </span>
          <input
            type="number"
            min={100}
            step={100}
            placeholder="e.g. 2000"
            disabled={!filters.text}
            value={filters.textMaxChars}
            onChange={(e) => update("textMaxChars", e.target.value)}
            className="w-full h-10 px-3 rounded-xl text-sm border outline-none disabled:opacity-45"
            style={{
              backgroundColor: "var(--bg-elevated)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-primary)",
            }}
          />
        </label>

        <label className="block sm:col-span-1 lg:col-span-1">
          <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
            Include Domains
          </span>
          <input
            type="text"
            placeholder="arxiv.org, docs.python.org"
            value={filters.includeDomainsText}
            onChange={(e) => update("includeDomainsText", e.target.value)}
            className="w-full h-10 px-3 rounded-xl text-sm border outline-none"
            style={{
              backgroundColor: "var(--bg-elevated)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-primary)",
            }}
          />
        </label>

        <label className="block sm:col-span-1 lg:col-span-1">
          <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
            Exclude Domains
          </span>
          <input
            type="text"
            placeholder="reddit.com, pinterest.com"
            value={filters.excludeDomainsText}
            onChange={(e) => update("excludeDomainsText", e.target.value)}
            className="w-full h-10 px-3 rounded-xl text-sm border outline-none"
            style={{
              backgroundColor: "var(--bg-elevated)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-primary)",
            }}
          />
        </label>

        <div className="grid grid-cols-2 gap-2">
          <label className="block">
            <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
              Start Date
            </span>
            <input
              type="date"
              value={filters.startDate}
              onChange={(e) => update("startDate", e.target.value)}
              className="w-full h-10 px-2.5 rounded-xl text-xs border outline-none"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-primary)",
              }}
            />
          </label>
          <label className="block">
            <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
              End Date
            </span>
            <input
              type="date"
              value={filters.endDate}
              onChange={(e) => update("endDate", e.target.value)}
              className="w-full h-10 px-2.5 rounded-xl text-xs border outline-none"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-primary)",
              }}
            />
          </label>
        </div>
      </div>

      <div
        className="mt-4 pt-4 border-t flex flex-wrap items-center gap-5"
        style={{ borderColor: "var(--border-subtle)" }}
      >
        <label className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer">
          <input
            type="checkbox"
            checked={filters.highlights}
            onChange={(e) => update("highlights", e.target.checked)}
            className="accent-teal-400 w-4 h-4 rounded"
          />
          <span>Highlights</span>
        </label>

        <label className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer">
          <input
            type="checkbox"
            checked={filters.text}
            onChange={(e) => update("text", e.target.checked)}
            className="accent-teal-400 w-4 h-4 rounded"
          />
          <span>Full-Text Excerpt</span>
        </label>

        <label className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer">
          <input
            type="checkbox"
            checked={filters.useCache}
            onChange={(e) => update("useCache", e.target.checked)}
            className="accent-amber-400 w-4 h-4 rounded"
          />
          <span>Use SQLite Cache</span>
        </label>
      </div>
    </section>
  );
}
