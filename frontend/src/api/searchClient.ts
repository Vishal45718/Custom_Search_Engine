import type {
  HealthStatus,
  PresetOption,
  SearchRequestPayload,
  SearchResponsePayload,
} from "../types/search";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") ?? "";

export class ApiClientError extends Error {
  public readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.trim()) {
      return body.detail;
    }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = body.detail[0] as { msg?: string; loc?: unknown[] };
      if (first?.msg) {
        const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : "";
        return field ? `${String(field)}: ${first.msg}` : first.msg;
      }
    }
  } catch {
    // Fallback to HTTP status text below.
  }
  return `Request failed with status ${response.status} ${response.statusText}`.trim();
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const headers: Record<string, string> = {
    ...(init?.body !== undefined ? { "Content-Type": "application/json" } : {}),
    ...((init?.headers as Record<string, string> | undefined) ?? {}),
  };

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
    });
  } catch {
    throw new ApiClientError(
      "Unable to reach the search API server. Ensure FastAPI is running on port 8000.",
      0
    );
  }

  if (!response.ok) {
    const message = await parseErrorDetail(response);
    throw new ApiClientError(message, response.status);
  }

  return (await response.json()) as T;
}

export async function executeSearch(
  payload: SearchRequestPayload
): Promise<SearchResponsePayload> {
  return requestJson<SearchResponsePayload>("/api/search", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchPresets(): Promise<PresetOption[]> {
  return requestJson<PresetOption[]>("/api/presets", { method: "GET" });
}

export async function fetchHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>("/api/health", { method: "GET" });
}
