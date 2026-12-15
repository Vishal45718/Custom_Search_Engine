import { useState } from "react";
import { Calendar, ChevronDown, ChevronUp, ExternalLink, Globe, User } from "lucide-react";
import type { SearchResultItem } from "../types/search";

interface ResultCardProps {
  item: SearchResultItem;
  index: number;
}

function getSafeDomain(source: string, url: string): string {
  if (source) return source;
  try {
    return new URL(url).hostname;
  } catch {
    return "";
  }
}

export function ResultCard({ item, index }: ResultCardProps) {
  const [faviconFailed, setFaviconFailed] = useState(false);
  const [textExpanded, setTextExpanded] = useState(false);

  const domain = getSafeDomain(item.source, item.url);
  const faviconUrl = domain
    ? `https://www.google.com/s2/favicons?domain=${encodeURIComponent(domain)}&sz=32`
    : "";
  const title = item.title || "(Untitled Result)";

  return (
    <article
      className="craft-card craft-card-interactive p-5 sm:p-6 animate-enter"
      style={{ animationDelay: `${Math.min(index * 45, 270)}ms` }}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <div
            className="w-7 h-7 rounded-xl flex items-center justify-center shrink-0 border overflow-hidden"
            style={{
              backgroundColor: "var(--bg-elevated)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-muted)",
            }}
          >
            {faviconUrl && !faviconFailed ? (
              <img
                src={faviconUrl}
                alt=""
                width={16}
                height={16}
                className="w-4 h-4 object-contain"
                onError={() => setFaviconFailed(true)}
              />
            ) : (
              <Globe className="w-3.5 h-3.5" />
            )}
          </div>

          {domain && (
            <span
              className="text-xs font-semibold px-2.5 py-0.5 rounded-full border truncate"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-secondary)",
              }}
            >
              {domain}
            </span>
          )}
        </div>

        <span className="text-xs font-semibold shrink-0" style={{ color: "var(--text-muted)" }}>
          #{index + 1}
        </span>
      </div>

      <h3 className="mt-3 text-base sm:text-lg font-bold leading-snug">
        {item.url ? (
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-start gap-1.5 hover:underline decoration-2 underline-offset-4"
            style={{ color: "var(--text-primary)" }}
          >
            <span>{title}</span>
            <ExternalLink className="w-3.5 h-3.5 mt-1 shrink-0 opacity-60" />
          </a>
        ) : (
          <span>{title}</span>
        )}
      </h3>

      {item.url && (
        <p className="mt-1 text-xs truncate" style={{ color: "var(--text-muted)" }}>
          {item.url}
        </p>
      )}

      {(item.author || item.published_date) && (
        <div
          className="mt-2.5 flex flex-wrap items-center gap-4 text-xs"
          style={{ color: "var(--text-secondary)" }}
        >
          {item.published_date && (
            <span className="inline-flex items-center gap-1.5">
              <Calendar className="w-3.5 h-3.5 opacity-70" />
              <span>{item.published_date}</span>
            </span>
          )}
          {item.author && (
            <span className="inline-flex items-center gap-1.5">
              <User className="w-3.5 h-3.5 opacity-70" />
              <span>{item.author}</span>
            </span>
          )}
        </div>
      )}

      {item.highlights.length > 0 && (
        <div className="mt-4 space-y-2">
          {item.highlights.map((snippet, sIdx) => (
            <blockquote
              key={sIdx}
              className="text-xs sm:text-sm leading-relaxed pl-3.5 py-1 border-l-2 rounded-r-lg"
              style={{
                borderColor: "var(--accent-teal)",
                backgroundColor: "var(--bg-elevated)",
                color: "var(--text-secondary)",
              }}
            >
              {snippet}
            </blockquote>
          ))}
        </div>
      )}

      {item.text && (
        <div className="mt-4 pt-3 border-t" style={{ borderColor: "var(--border-subtle)" }}>
          <button
            type="button"
            onClick={() => setTextExpanded((prev) => !prev)}
            className="text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
            style={{ color: "var(--accent-teal)" }}
          >
            {textExpanded ? (
              <>
                <ChevronUp className="w-3.5 h-3.5" />
                <span>Hide Full-Text Excerpt</span>
              </>
            ) : (
              <>
                <ChevronDown className="w-3.5 h-3.5" />
                <span>View Full-Text Excerpt ({item.text.length.toLocaleString()} chars)</span>
              </>
            )}
          </button>

          {textExpanded && (
            <div
              className="mt-3 p-3.5 rounded-2xl text-xs sm:text-sm leading-relaxed whitespace-pre-wrap max-h-80 overflow-y-auto border"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-secondary)",
              }}
            >
              {item.text}
            </div>
          )}
        </div>
      )}
    </article>
  );
}
