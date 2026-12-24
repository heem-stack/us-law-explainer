import type { CodeTreeNode, LawExplainerApiClient, SearchResult, StatuteDetail, Topic } from "./types";
import { MOCK_STATUTES, MOCK_JURISDICTIONS } from "./mock-data";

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

const STOP_WORDS = new Set([
  "a", "an", "the", "is", "are", "do", "does", "did", "can", "i", "my", "me", "to", "of", "in",
  "on", "for", "and", "or", "what", "how", "when", "where", "about", "have", "has", "had", "will",
  "would", "should", "must", "shall", "that", "this", "it", "be", "you", "your",
]);

function searchTokens(query: string): string[] {
  return query
    .toLowerCase()
    .split(/[^a-z0-9§.]+/i)
    .filter((t) => t.length > 1 && !STOP_WORDS.has(t));
}

function searchableText(statute: StatuteDetail): string {
  return [
    statute.heading,
    statute.citation,
    statute.snippet,
    statute.plainLanguageSummary,
    statute.originalText,
    statute.jurisdiction.name,
    ...statute.topics,
  ]
    .join(" ")
    .toLowerCase();
}

/**
 * Hybrid keyword + natural-language matching, approximated for mock data:
 * a real exact-citation or substring match always counts, and otherwise a
 * statute matches if a meaningful share of the query's significant words
 * appear anywhere in its searchable text — so a natural-language question
 * like "can police search my car?" matches on "police"/"search"/"car"
 * rather than requiring the literal phrase, the way the real hybrid
 * (tsvector + pgvector) search in docs/mvp-tech-spec.md §5 would.
 */
function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Whole-word match, so a short token like "go" doesn't match inside "goods". */
function containsWord(haystack: string, token: string): boolean {
  return new RegExp(`\\b${escapeRegExp(token)}\\b`, "i").test(haystack);
}

function matchesQuery(statute: StatuteDetail, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;

  const haystack = searchableText(statute);
  if (haystack.includes(q)) return true;

  const tokens = searchTokens(query);
  if (tokens.length === 0) return false;

  const matchedTokens = tokens.filter((t) => containsWord(haystack, t));
  // Require at least one real match, and (for multi-word queries) that
  // it's not just a single incidental word overlapping.
  return tokens.length === 1 ? matchedTokens.length === 1 : matchedTokens.length >= 2;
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

  async getJurisdictionCode(jurisdictionId) {
    // Approximates the real /jurisdiction/:id/code tree shape with a flat
    // list of leaf nodes (one per mock statute in that jurisdiction) --
    // enough to exercise the browse UI against mock data without a real
    // multi-level code hierarchy to mirror.
    const nodes: CodeTreeNode[] = MOCK_STATUTES.filter((s) => s.jurisdiction.id === jurisdictionId).map(
      (s, i) => ({
        id: s.id,
        nodeType: "section",
        citation: s.citation,
        heading: s.heading,
        sortOrder: i,
        children: [],
      }),
    );
    return delay(nodes);
  },
};
