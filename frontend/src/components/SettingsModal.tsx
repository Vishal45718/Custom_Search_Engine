import { X } from "lucide-react";
import type { SearchSettings, SearchType } from "../types/search";

interface SettingsModalProps {
  open: boolean;
  settings: SearchSettings;
  onSave: (next: SearchSettings) => void;
  onClose: () => void;
}

export function SettingsModal({ open, settings, onSave, onClose }: SettingsModalProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Search settings"
    >
      <div className="craft-card w-full max-w-md p-6 animate-enter">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h2 className="text-base font-bold">Default Search Preferences</h2>
            <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
              Persisted locally in your browser.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="p-1.5 rounded-full cursor-pointer border"
            style={{
              backgroundColor: "var(--bg-elevated)",
              borderColor: "var(--border-subtle)",
              color: "var(--text-secondary)",
            }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="space-y-4">
          <label className="block">
            <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
              Default Search Type
            </span>
            <select
              value={settings.defaultSearchType}
              onChange={(e) =>
                onSave({ ...settings, defaultSearchType: e.target.value as SearchType })
              }
              className="w-full h-10 px-3 rounded-xl text-sm border outline-none"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-primary)",
              }}
            >
              <option value="auto">Auto (recommended)</option>
              <option value="neural">Neural</option>
              <option value="keyword">Keyword</option>
              <option value="lite">Lite</option>
            </select>
          </label>

          <label className="block">
            <span className="text-xs font-semibold block mb-1.5" style={{ color: "var(--text-secondary)" }}>
              Default Result Count (1–25)
            </span>
            <input
              type="number"
              min={1}
              max={25}
              value={settings.defaultNumResults}
              onChange={(e) => {
                const parsed = Number.parseInt(e.target.value, 10);
                onSave({
                  ...settings,
                  defaultNumResults: Number.isNaN(parsed)
                    ? 5
                    : Math.min(25, Math.max(1, parsed)),
                });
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
              SQLite Cache TTL in Seconds (leave blank for no expiry)
            </span>
            <input
              type="number"
              min={0}
              placeholder="No expiration"
              value={settings.cacheTtlSeconds ?? ""}
              onChange={(e) => {
                const raw = e.target.value.trim();
                if (!raw) {
                  onSave({ ...settings, cacheTtlSeconds: null });
                  return;
                }
                const parsed = Number.parseInt(raw, 10);
                onSave({
                  ...settings,
                  cacheTtlSeconds: Number.isNaN(parsed) || parsed < 0 ? 0 : parsed,
                });
              }}
              className="w-full h-10 px-3 rounded-xl text-sm border outline-none"
              style={{
                backgroundColor: "var(--bg-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-primary)",
              }}
            />
          </label>

          <label className="flex items-center justify-between pt-2 cursor-pointer">
            <span className="text-xs font-semibold" style={{ color: "var(--text-secondary)" }}>
              Enable SQLite Cache by Default
            </span>
            <input
              type="checkbox"
              checked={settings.defaultUseCache}
              onChange={(e) => onSave({ ...settings, defaultUseCache: e.target.checked })}
              className="accent-teal-400 w-4 h-4 rounded"
            />
          </label>
        </div>

        <div className="mt-6 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2 rounded-full text-xs font-bold cursor-pointer"
            style={{
              backgroundColor: "var(--accent-teal)",
              color: "#071312",
            }}
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
