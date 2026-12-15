export type SearchType = "auto" | "neural" | "keyword" | "lite";
export type PresetName = "general" | "docs" | "research" | "news";
export type ThemeMode = "dark" | "light";

export interface SearchRequestPayload {
  query: string;
  preset?: PresetName | null;
  search_type?: SearchType | null;
  num_results?: number | null;
  include_domains?: string[] | null;
  exclude_domains?: string[] | null;
  start_date?: string | null;
  end_date?: string | null;
  highlights: boolean;
  text: boolean;
  text_max_chars?: number | null;
  use_cache: boolean;
  cache_ttl?: number | null;
}

export interface SearchResultItem {
  title: string | null;
  url: string;
  source: string;
  published_date: string | null;
  author: string | null;
  highlights: string[];
  text: string | null;
}

export interface SearchResponsePayload {
  query: string;
  preset: string | null;
  search_type: SearchType | string;
  resolved_search_type: string | null;
  num_results: number;
  result_count: number;
  source: "LIVE EXA" | "CACHE";
  from_cache: boolean;
  cached_at: string | null;
  request_id: string | null;
  results: SearchResultItem[];
}

export interface PresetOption {
  name: PresetName;
  label: string;
  description: string;
  search_type: SearchType;
  num_results: number;
  include_domains: string[];
  exclude_domains: string[];
  start_date: string | null;
}

export interface HealthStatus {
  status: "ok";
  api_key_configured: boolean;
  cache_db_path: string;
  presets: string[];
}

export interface SearchSettings {
  defaultSearchType: SearchType;
  defaultNumResults: number;
  defaultUseCache: boolean;
  cacheTtlSeconds: number | null;
}

export interface RecentSearchEntry {
  id: string;
  query: string;
  preset: PresetName;
  searchType: SearchType;
  timestamp: string;
}

export interface FilterDraft {
  searchType: SearchType;
  numResults: number;
  includeDomainsText: string;
  excludeDomainsText: string;
  startDate: string;
  endDate: string;
  highlights: boolean;
  text: boolean;
  textMaxChars: string;
  useCache: boolean;
}
