import type { HealthStatus, PresetName } from "../types/search";

export type NavSection = "search" | "results" | "filters" | "settings";

interface HeaderProps {
  activeSection: NavSection;
  onNavigate: (section: NavSection) => void;
  selectedPreset: PresetName;
  hasResults: boolean;
  health: HealthStatus | null;
  healthError: boolean;
}

const RAYS = Array.from({ length: 24 }, (_, idx) => {
  const angle = (idx * 15 * Math.PI) / 180;
  const inner = idx % 2 === 0 ? 5.2 : 6.4;
  const outer = idx % 2 === 0 ? 13.8 : 12.0;
  return {
    x1: 16 + Math.cos(angle) * inner,
    y1: 16 + Math.sin(angle) * inner,
    x2: 16 + Math.cos(angle) * outer,
    y2: 16 + Math.sin(angle) * outer,
  };
});

function SunburstMark() {
  return (
    <svg
      width="32"
      height="32"
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <defs>
        <linearGradient id="exa-ray-grad" x1="2" y1="2" x2="30" y2="30" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#ffe776" />
          <stop offset="35%" stopColor="#ffd000" />
          <stop offset="70%" stopColor="#86ca8a" />
          <stop offset="100%" stopColor="#78d0cd" />
        </linearGradient>
      </defs>
      {RAYS.map((ray, index) => (
        <line
          key={index}
          x1={ray.x1.toFixed(2)}
          y1={ray.y1.toFixed(2)}
          x2={ray.x2.toFixed(2)}
          y2={ray.y2.toFixed(2)}
          stroke="url(#exa-ray-grad)"
          strokeWidth={index % 2 === 0 ? "1.35" : "1"}
          strokeLinecap="round"
          opacity={index % 2 === 0 ? 0.95 : 0.65}
        />
      ))}
      <circle cx="16" cy="16" r="2.2" fill="#fafafa" />
    </svg>
  );
}

const NAV_ITEMS: { id: NavSection; label: string }[] = [
  { id: "search", label: "Search" },
  { id: "results", label: "Results" },
  { id: "filters", label: "Filters" },
  { id: "settings", label: "Settings" },
];

export function Header({
  activeSection,
  onNavigate,
  selectedPreset,
  hasResults,
  health,
  healthError,
}: HeaderProps) {
  let statusText = "Checking";
  let dotColor = "bg-[#ffd000]";
  if (healthError) {
    statusText = "Offline";
    dotColor = "bg-rose-500";
  } else if (health) {
    if (health.api_key_configured) {
      statusText = "Exa Ready";
      dotColor = "bg-[#78d0cd]";
    } else {
      statusText = "Key Missing";
      dotColor = "bg-[#ffd000]";
    }
  }

  return (
    <header
      className="w-full border-b"
      style={{
        borderColor: "var(--border-subtle)",
        backgroundColor: "rgba(12, 12, 12, 0.85)",
        backdropFilter: "blur(12px)",
      }}
    >
      <div className="w-full max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <SunburstMark />
          <div className="flex items-center gap-2 min-w-0">
            <span className="text-sm sm:text-base font-semibold tracking-tight text-[#ffffff]">
              ExaSearch
            </span>
            <span
              className="hidden md:inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium capitalize border"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-secondary)",
              }}
            >
              {selectedPreset}
            </span>
          </div>
        </div>

        <nav
          aria-label="Primary navigation"
          className="flex items-center gap-1 p-1 rounded-full border"
          style={{
            backgroundColor: "var(--bg-surface)",
            borderColor: "var(--border-subtle)",
          }}
        >
          {NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            const isDisabled = item.id === "results" && !hasResults;
            return (
              <button
                key={item.id}
                type="button"
                disabled={isDisabled}
                onClick={() => onNavigate(item.id)}
                className="px-3 py-1 rounded-full text-xs font-medium cursor-pointer transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                style={{
                  backgroundColor: isActive ? "var(--bg-elevated)" : "transparent",
                  color: isActive ? "var(--text-heading)" : "var(--text-secondary)",
                }}
              >
                {item.label}
              </button>
            );
          })}
        </nav>

        <div
          className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border"
          style={{
            backgroundColor: "var(--bg-surface)",
            borderColor: "var(--border-subtle)",
            color: "var(--text-secondary)",
          }}
          title={health?.cache_db_path ? `Cache DB: ${health.cache_db_path}` : undefined}
        >
          <span className={`w-1.5 h-1.5 rounded-full ${dotColor}`} />
          <span>{statusText}</span>
        </div>
      </div>
    </header>
  );
}
