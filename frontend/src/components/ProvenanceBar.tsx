import { Database, Download, FileText, Zap } from "lucide-react";
import type { SearchResponsePayload } from "../types/search";
import { exportAsJson, exportAsMarkdown } from "../utils/export";

interface ProvenanceBarProps {
  data: SearchResponsePayload;
}

function formatTimestamp(iso: string | null): string | null {
  if (!iso) return null;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString();
}

export function ProvenanceBar({ data }: ProvenanceBarProps) {
  const isCached = data.from_cache || data.source === "CACHE";
  const formattedCachedAt = formatTimestamp(data.cached_at);

  return (
    <div className="craft-card p-4 sm:px-5 sm:py-3.5 flex flex-wrap items-center justify-between gap-3 animate-enter">
      <div className="flex flex-wrap items-center gap-2.5 text-xs">
        <span
          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full font-bold tracking-wide border"
          style={
            isCached
              ? {
                  backgroundColor: "var(--accent-amber-bg)",
                  borderColor: "var(--accent-amber-border)",
                  color: "var(--accent-amber)",
                }
              : {
                  backgroundColor: "var(--accent-teal-bg)",
                  borderColor: "var(--accent-teal-border)",
                  color: "var(--accent-teal)",
                }
          }
        >
          {isCached ? <Database className="w-3.5 h-3.5" /> : <Zap className="w-3.5 h-3.5" />}
          <span>{isCached ? "SQLITE CACHE" : "LIVE EXA"}</span>
        </span>

        {isCached && formattedCachedAt && (
          <span className="text-xs" style={{ color: "var(--text-muted)" }}>
            Cached {formattedCachedAt}
          </span>
        )}

        <span
          className="px-2.5 py-1 rounded-full font-medium border"
          style={{
            backgroundColor: "var(--bg-elevated)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-secondary)",
          }}
        >
          Mode: <strong style={{ color: "var(--text-primary)" }}>{data.search_type}</strong>
        </span>

        <span
          className="px-2.5 py-1 rounded-full font-medium border"
          style={{
            backgroundColor: "var(--bg-elevated)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-secondary)",
          }}
        >
          Preset: <strong style={{ color: "var(--text-primary)" }}>{data.preset ?? "general"}</strong>
        </span>

        <span className="font-semibold" style={{ color: "var(--text-secondary)" }}>
          {data.result_count} {data.result_count === 1 ? "result" : "results"}
        </span>
      </div>

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => exportAsJson(data)}
          className="px-3 py-1.5 rounded-full text-xs font-semibold border flex items-center gap-1.5 cursor-pointer transition-colors"
          style={{
            backgroundColor: "var(--bg-elevated)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-primary)",
          }}
        >
          <Download className="w-3.5 h-3.5" />
          <span>.json</span>
        </button>
        <button
          type="button"
          onClick={() => exportAsMarkdown(data)}
          className="px-3 py-1.5 rounded-full text-xs font-semibold border flex items-center gap-1.5 cursor-pointer transition-colors"
          style={{
            backgroundColor: "var(--bg-elevated)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-primary)",
          }}
        >
          <FileText className="w-3.5 h-3.5" />
          <span>.md</span>
        </button>
      </div>
    </div>
  );
}
