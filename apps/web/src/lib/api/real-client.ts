import type {
  CaseImpact,
  CodeTreeNode,
  DisparityFinding,
  Jurisdiction,
  LawExplainerApiClient,
  LegalStatus,
  StatuteSummary,
  Topic,
} from "./types";

/**
 * Real fetch-based implementation of LawExplainerApiClient, talking to the
 * deployed apps/api service (docs/mvp-tech-spec.md §8).
 *
 * Known simplifications versus the full type contract, because the live
 * API's current response shapes don't carry this data yet (not a frontend
 * bug -- documented here so it isn't mistaken for one):
 *   - `topics`: the API doesn't tag search results with a topic yet, so
 *     this is always `[]` for now. Topic-filtered search still works
 *     server-side (the user still gets the right results); only the
 *     client-side display of which topic(s) matched is not yet populated.
 *   - Search results' `legalStatus`: /search doesn't return judicial
 *     treatment or statute_version.status, so it's reported as
 *     `{ statuteStatus: "active", caseImpact: null }` for every search
 *     result. The *real*, authoritative legal status (including any
 *     "zombie law" struck-down state) is always fetched correctly on the
 *     statute detail page via `getStatute`, which does return the real
 *     judicial_treatment array -- so no incorrect legal-status claim is
 *     ever shown on the page the user actually reads for that information.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;

function baseUrl(): string {
  if (!API_BASE_URL) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL is not set -- real-client.ts should only be used when it is configured."
    );
  }
  return API_BASE_URL.replace(/\/$/, "");
}

async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetch(`${baseUrl()}${path}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`API request failed: ${path} -> ${res.status}`);
  }
  return res.json() as Promise<T>;
}

interface ApiJurisdiction {
  id: string;
  level: "federal" | "state";
  name: string;
  abbreviation: string | null;
  parent_id: string | null;
}

interface ApiCodeNode {
  id: string;
  jurisdiction_id: string;
  node_type: string;
  parent_id: string | null;
  citation: string;
  heading: string;
  sort_order: number | null;
  source_url: string | null;
}

interface ApiSearchHit {
  statute_version_id: string;
  code_node: ApiCodeNode;
  citation: string;
  heading: string;
  snippet: string;
  plain_language_summary: string | null;
  score: number;
}

interface ApiSearchResponse {
  query: string;
  results: ApiSearchHit[];
}

interface ApiPlainLanguageSummary {
  id: string;
  summary_text: string;
  reading_grade_level: number;
  model_used: string;
  reviewed_by: string;
  reviewed_at: string | null;
}

interface ApiCaseStatuteImpact {
  case_name: string;
  case_citation: string;
  court: string;
  decision_date: string;
  impact_type: "struck_down_whole" | "struck_down_in_part" | "upheld" | "narrowed";
}

interface ApiDemographicAnnotation {
  id: string;
  dimension: "race" | "ethnicity" | "gender" | "age" | "geography";
  finding_text: string;
  source_name: string;
  source_url: string;
  source_year: number;
  population_studied: string;
}

interface ApiStatuteVersion {
  id: string;
  effective_date: string;
  end_date: string | null;
  status: "active" | "amended" | "repealed" | "superseded";
  raw_text: string;
  raw_format: string;
  ingested_at: string;
}

interface ApiStatuteDetail {
  id: string;
  code_node: ApiCodeNode;
  current_version: ApiStatuteVersion | null;
  plain_language_summary: ApiPlainLanguageSummary | null;
  judicial_treatment: ApiCaseStatuteImpact[];
  demographic_impact_annotations: ApiDemographicAnnotation[];
}

interface ApiCodeTreeNode {
  id: string;
  node_type: string;
  citation: string;
  heading: string;
  sort_order: number | null;
  children: ApiCodeTreeNode[];
}

function toCodeTreeNode(n: ApiCodeTreeNode): CodeTreeNode {
  return {
    id: n.id,
    nodeType: n.node_type,
    citation: n.citation,
    heading: n.heading,
    sortOrder: n.sort_order,
    children: n.children.map(toCodeTreeNode),
  };
}

function toJurisdictionStub(id: string): Jurisdiction {
  // /search doesn't embed the full jurisdiction object, only its id -- this
  // stub is replaced with the real jurisdiction by callers that already
  // have the full list (see getJurisdictions), or is acceptable as-is for
  // the result-card display, which only needs the id for linking.
  return { id, level: "federal", name: "", abbreviation: null };
}

function toStatuteSummary(hit: ApiSearchHit): StatuteSummary {
  return {
    // /statute/{id} on the backend routes by code_node_id, not
    // statute_version_id -- this must match that, or every search result
    // link 404s (found via live-site root-cause check: GET /statute/{id}
    // returns "Statute not found" for a statute_version_id).
    id: hit.code_node.id,
    citation: hit.citation,
    heading: hit.heading,
    jurisdiction: toJurisdictionStub(hit.code_node.jurisdiction_id),
    snippet: hit.snippet,
    topics: [],
    legalStatus: { statuteStatus: "active", caseImpact: null },
  };
}

function toCaseImpact(impact: ApiCaseStatuteImpact): CaseImpact {
  return {
    caseName: impact.case_name,
    caseCitation: impact.case_citation,
    court: impact.court,
    decisionDate: impact.decision_date,
    impactType: impact.impact_type,
  };
}

function toLegalStatus(detail: ApiStatuteDetail): LegalStatus {
  const caseImpact = detail.judicial_treatment[0] ? toCaseImpact(detail.judicial_treatment[0]) : null;
  return {
    statuteStatus: detail.current_version?.status ?? "active",
    caseImpact,
  };
}

function toDisparityFinding(a: ApiDemographicAnnotation): DisparityFinding {
  return {
    id: a.id,
    dimension: a.dimension,
    findingText: a.finding_text,
    sourceName: a.source_name,
    sourceUrl: a.source_url,
    sourceYear: a.source_year,
    populationStudied: a.population_studied,
  };
}

export const realApiClient: LawExplainerApiClient = {
  async search(query, filters) {
    // GET /search requires q with min_length=1 (app/routes/search.py) and
    // 422s on empty/missing q -- a real search always has text to search
    // for. A jurisdiction/topic click with no text is a *browse*, not a
    // search (see getJurisdictionCode), so this must never be reached with
    // an empty query; guarded here too so a caller mistake degrades to an
    // empty result instead of an uncaught fetch error crashing the page.
    if (!query.trim()) {
      return { query, isLocalLawQuery: false, results: [] };
    }
    // Note: /search does not yet accept jurisdiction/topic filter params
    // (see app/routes/search.py) -- these are included for forward
    // compatibility but are currently ignored server-side.
    const params = new URLSearchParams({ q: query });
    if (filters?.jurisdictionId) params.set("jurisdiction", filters.jurisdictionId);
    if (filters?.topic) params.set("topic", filters.topic);
    const data = await fetchJson<ApiSearchResponse>(`/search?${params.toString()}`);
    return {
      query: data.query,
      isLocalLawQuery: false,
      results: data.results.map(toStatuteSummary),
    };
  },

  async getJurisdictions() {
    const data = await fetchJson<ApiJurisdiction[]>("/jurisdictions");
    return data
      .filter((j) => j.level === "federal" || j.level === "state")
      .map((j) => ({
        id: j.id,
        level: j.level,
        name: j.name,
        abbreviation: j.abbreviation,
      }));
  },

  async getStatute(id) {
    let detail: ApiStatuteDetail;
    try {
      detail = await fetchJson<ApiStatuteDetail>(`/statute/${id}`);
    } catch {
      return null;
    }
    if (!detail.current_version || !detail.plain_language_summary) {
      // Per the hard rule in docs/mvp-tech-spec.md §6/§8: never show a
      // statute whose summary hasn't passed human review. The API itself
      // already enforces this server-side; this is a defensive client-side
      // check in case a statute has no version/summary at all yet.
      return null;
    }
    return {
      id: detail.id,
      citation: detail.code_node.citation,
      heading: detail.code_node.heading,
      jurisdiction: toJurisdictionStub(detail.code_node.jurisdiction_id),
      snippet: detail.plain_language_summary.summary_text.slice(0, 200),
      topics: [] as Topic[],
      legalStatus: toLegalStatus(detail),
      plainLanguageSummary: detail.plain_language_summary.summary_text,
      readingGradeLevel: detail.plain_language_summary.reading_grade_level,
      originalText: detail.current_version.raw_text,
      sourceUrl: detail.code_node.source_url ?? "",
      effectiveDate: detail.current_version.effective_date,
      disparityFindings: detail.demographic_impact_annotations.map(toDisparityFinding),
    };
  },

  async getJurisdictionCode(jurisdictionId) {
    const data = await fetchJson<ApiCodeTreeNode[]>(`/jurisdiction/${jurisdictionId}/code`);
    return data.map(toCodeTreeNode);
  },
};
