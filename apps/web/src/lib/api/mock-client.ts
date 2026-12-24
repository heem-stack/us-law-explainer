import type { LawExplainerApiClient, SearchResult, StatuteDetail, Topic } from "./types";
import { MOCK_STATUTES, MOCK_JURISDICTIONS } from "./mock-data";
import { ALL_STATES } from "@/lib/us-states";

/** Fake network latency so loading states are exercised like the real API. */
function delay<T>(value: T, ms = 150): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(value), ms));
}

const LOCAL_LAW_HINTS = ["county", "city of", "municipal", "ordinance", "township", "borough of", "parish"];

/**
 * A query "looks local" if it names a city/county-type jurisdiction rather
 * than a state or the federal government. County/city law is explicitly
 * out of scope for MVP (docs/mvp-tech-spec.md §1.2) — queries like this get
 * routed to the local-law stub instead of a (nonexistent) result set.
 */
function looksLikeLocalLawQuery(query: string): boolean {
  const q = query.toLowerCase();
  return LOCAL_LAW_HINTS.some((hint) => q.includes(hint));
}

function matchesQuery(statute: StatuteDetail, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return (
    statute.heading.toLowerCase().includes(q) ||
    statute.citation.toLowerCase().includes(q) ||
    statute.snippet.toLowerCase().includes(q) ||
    statute.plainLanguageSummary.toLowerCase().includes(q) ||
    statute.jurisdiction.name.toLowerCase().includes(q) ||
    statute.topics.some((t) => t.toLowerCase().includes(q))
  );
}

export const mockApiClient: LawExplainerApiClient = {
  async search(query, filters) {
    const isLocalLawQuery = looksLikeLocalLawQuery(query);

    let results = MOCK_STATUTES;
    if (filters?.jurisdictionId) {
      results = results.filter((s) => s.jurisdiction.id === filters.jurisdictionId);
    }
    if (filters?.topic) {
      results = results.filter((s) => s.topics.includes(filters.topic as Topic));
    }
    if (!isLocalLawQuery && query.trim()) {
      results = results.filter((s) => matchesQuery(s, query));
    }

    const summaries = results.map(({ ...rest }) => rest);

    return delay<SearchResult>({
      query,
      isLocalLawQuery,
      results: summaries,
    });
  },

  async getJurisdictions() {
    // Federal + the states we have mock statutes for, plus the full state
    // list is available separately via `src/lib/us-states.ts` for the
    // jurisdiction picker (which doesn't require mock statutes to exist).
    return delay([...MOCK_JURISDICTIONS]);
  },

  async getStatute(id) {
    const statute = MOCK_STATUTES.find((s) => s.id === id) ?? null;
    return delay(statute);
  },
};

export function isKnownStateCode(code: string): boolean {
  return ALL_STATES.some((s) => s.code.toLowerCase() === code.toLowerCase());
}
