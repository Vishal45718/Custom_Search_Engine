import { AlertTriangle, Compass, SearchX } from "lucide-react";

export function LoadingSkeletons() {
  return (
    <div className="space-y-4 mt-5" aria-label="Loading search results">
      {[0, 1, 2].map((idx) => (
        <div key={idx} className="craft-card p-6 animate-pulse">
          <div className="flex items-center gap-3">
            <div className="w-7 h-7 rounded-xl bg-white/10" />
            <div className="h-4 w-28 rounded-full bg-white/10" />
          </div>
          <div className="mt-4 h-5 w-3/4 rounded-lg bg-white/10" />
          <div className="mt-2 h-3 w-1/2 rounded-lg bg-white/5" />
          <div className="mt-4 h-12 w-full rounded-xl bg-white/5" />
        </div>
      ))}
    </div>
  );
}

export function ErrorBanner({
  message,
  onDismiss,
}: {
  message: string;
  onDismiss?: () => void;
}) {
  return (
    <div
      role="alert"
      className="craft-card p-4 sm:p-5 mt-5 border flex items-start justify-between gap-4 animate-enter"
      style={{
        borderColor: "rgba(244, 63, 94, 0.45)",
        backgroundColor: "rgba(244, 63, 94, 0.08)",
      }}
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
        <div>
          <h3 className="text-sm font-bold text-rose-300">Search could not be completed</h3>
          <p className="text-xs sm:text-sm mt-1" style={{ color: "var(--text-primary)" }}>
            {message}
          </p>
        </div>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs font-semibold px-3 py-1 rounded-full border cursor-pointer shrink-0"
          style={{
            borderColor: "rgba(244, 63, 94, 0.35)",
            color: "var(--text-secondary)",
          }}
        >
          Dismiss
        </button>
      )}
    </div>
  );
}

export function ZeroResultsState({ query }: { query: string }) {
  return (
    <div className="craft-card p-8 sm:p-10 mt-5 text-center animate-enter">
      <div
        className="w-12 h-12 rounded-2xl mx-auto flex items-center justify-center border"
        style={{
          backgroundColor: "var(--bg-elevated)",
          borderColor: "var(--border-subtle)",
          color: "var(--text-muted)",
        }}
      >
        <SearchX className="w-6 h-6" />
      </div>
      <h3 className="mt-4 text-base font-bold">No results matched &ldquo;{query}&rdquo;</h3>
      <p className="mt-1.5 text-xs sm:text-sm max-w-md mx-auto" style={{ color: "var(--text-secondary)" }}>
        Try broadening your domain filters, clearing the date window, or switching the search type to{" "}
        <strong>Auto</strong> or <strong>Neural</strong>.
      </p>
    </div>
  );
}

export function EmptyWelcomeState() {
  return (
    <div className="craft-card p-7 sm:p-9 mt-6 text-center animate-enter">
      <div
        className="w-11 h-11 rounded-2xl mx-auto flex items-center justify-center border"
        style={{
          backgroundColor: "var(--accent-teal-bg)",
          borderColor: "var(--accent-teal-border)",
          color: "var(--accent-teal)",
        }}
      >
        <Compass className="w-5 h-5" />
      </div>
      <h3 className="mt-3.5 text-sm sm:text-base font-bold">Ready for live &amp; cached search</h3>
      <p className="mt-1.5 text-xs sm:text-sm max-w-lg mx-auto" style={{ color: "var(--text-secondary)" }}>
        Choose a preset like <strong>Docs</strong>, <strong>Research</strong>, or{" "}
        <strong>News</strong>, open <strong>Advanced Filters</strong> to target specific domains or
        dates, and export results as JSON or Markdown.
      </p>
    </div>
  );
}
