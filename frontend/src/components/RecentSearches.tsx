import { Clock, Trash2, X } from "lucide-react";
import type { RecentSearchEntry } from "../types/search";

interface RecentSearchesProps {
  items: RecentSearchEntry[];
  onSelect: (entry: RecentSearchEntry) => void;
  onRemove: (id: string) => void;
  onClear: () => void;
}

export function RecentSearches({ items, onSelect, onRemove, onClear }: RecentSearchesProps) {
  if (items.length === 0) return null;

  return (
    <section className="w-full max-w-3xl mx-auto mt-5 px-1">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold" style={{ color: "var(--text-muted)" }}>
          <Clock className="w-3.5 h-3.5" />
          <span>Recent Searches</span>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="text-[11px] font-medium flex items-center gap-1 cursor-pointer opacity-75 hover:opacity-100"
          style={{ color: "var(--text-muted)" }}
        >
          <Trash2 className="w-3 h-3" />
          <span>Clear</span>
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {items.map((item) => (
          <div
            key={item.id}
            className="inline-flex items-center gap-1.5 pl-3 pr-1.5 py-1 rounded-full text-xs border"
            style={{
              backgroundColor: "var(--bg-surface)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-secondary)",
            }}
          >
            <button
              type="button"
              onClick={() => onSelect(item)}
              className="cursor-pointer font-medium hover:underline truncate max-w-[200px]"
              style={{ color: "var(--text-primary)" }}
            >
              {item.query}
            </button>
            <span
              className="text-[10px] uppercase px-1.5 py-0.5 rounded-full"
              style={{
                backgroundColor: "var(--bg-elevated)",
                color: "var(--text-muted)",
              }}
            >
              {item.preset}
            </span>
            <button
              type="button"
              onClick={() => onRemove(item.id)}
              aria-label={`Remove ${item.query} from recent searches`}
              className="p-0.5 rounded-full cursor-pointer opacity-60 hover:opacity-100"
            >
              <X className="w-3 h-3" />
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}
