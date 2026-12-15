import { Moon, Settings, Sparkles, Sun } from "lucide-react";
import type { HealthStatus, ThemeMode } from "../types/search";

interface HeaderProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  onOpenSettings: () => void;
  health: HealthStatus | null;
  healthError: boolean;
}

export function Header({
  theme,
  onToggleTheme,
  onOpenSettings,
  health,
  healthError,
}: HeaderProps) {
  let statusText = "Checking API...";
  let dotColor = "bg-amber-400";
  if (healthError) {
    statusText = "API Offline";
    dotColor = "bg-rose-500";
  } else if (health) {
    if (health.api_key_configured) {
      statusText = "Exa Ready";
      dotColor = "bg-emerald-400";
    } else {
      statusText = "API Key Missing";
      dotColor = "bg-amber-400";
    }
  }

  return (
    <header className="w-full max-w-5xl mx-auto px-4 sm:px-6 pt-6 pb-2 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <div
          className="h-10 w-10 rounded-2xl flex items-center justify-center border"
          style={{
            backgroundColor: "var(--accent-teal-bg)",
            borderColor: "var(--accent-teal-border)",
            color: "var(--accent-teal)",
          }}
        >
          <Sparkles className="w-5 h-5" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <span className="text-base sm:text-lg font-bold tracking-tight">ExaSearch</span>
            <span
              className="text-[11px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full border"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-secondary)",
              }}
            >
              Studio
            </span>
          </div>
          <p className="text-xs hidden sm:block" style={{ color: "var(--text-muted)" }}>
            Neural &amp; keyword web search with local SQLite provenance
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-2.5">
        <div
          className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border"
          style={{
            backgroundColor: "var(--bg-surface)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-secondary)",
          }}
          title={health?.cache_db_path ? `Cache DB: ${health.cache_db_path}` : undefined}
        >
          <span className={`w-2 h-2 rounded-full ${dotColor}`} />
          <span>{statusText}</span>
        </div>

        <button
          type="button"
          onClick={onToggleTheme}
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          className="h-9 w-9 rounded-full flex items-center justify-center border cursor-pointer transition-colors"
          style={{
            backgroundColor: "var(--bg-surface)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-secondary)",
          }}
        >
          {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>

        <button
          type="button"
          onClick={onOpenSettings}
          aria-label="Open search settings"
          className="h-9 px-3 rounded-full flex items-center gap-1.5 border text-xs font-semibold cursor-pointer transition-colors"
          style={{
            backgroundColor: "var(--bg-surface)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-primary)",
          }}
        >
          <Settings className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Settings</span>
        </button>
      </div>
    </header>
  );
}
