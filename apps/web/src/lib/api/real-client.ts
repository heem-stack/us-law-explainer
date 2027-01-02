import type {
  CourtRuling,
  CoverageItem,
  LawExplainerApiClient,
  LawLink,
  LawVersion,
  RelatedLaw,
  RulingType,
  StatedDates,
  TopicGroup,
  TopicLaws,
  StatuteStatus,
} from "./types";

/** Talks to apps/api. The Api* shapes below are apps/api/app/schemas.py. */

const SEARCH_PAGE_SIZE = 20;
/** The API's ceiling on `offset` for /search. */
const SEARCH_MAX_OFFSET = 200;
const CODE_PAGE_SIZE = 100;

/** Waits between tries, in milliseconds. When a new version of the API takes
 * over, nothing answers for up to about 20 seconds. */
const RETRY_WAITS = [500, 1000, 2000, 3000, 4000, 5000, 5000];

/** Whether the host answered because the API itself was not running. Its 404
 * ("Application not found") must not pass for a law that does not exist. */
const notRunning = (res: Response) => [502, 503, 504].includes(res.status) || res.headers.has("x-railway-fallback");

async function request(url: string): Promise<Response> {
  for (let tries = 0; ; tries++) {
    const last = tries === RETRY_WAITS.length;
    try {
      const res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(20_000) });
      if (last || !notRunning(res)) return res;
      await res.body?.cancel();
    } catch (error) {
      // A slow answer is not a missing one: asking again would double the wait.
      if (last || (error instanceof Error && error.name === "TimeoutError")) throw error;
    }
    await new Promise((resolve) => setTimeout(resolve, RETRY_WAITS[tries]));
  }
}

/** Null when the API says there is no such thing; throws when it fails. */
async function fetchOrNull<T>(path: string): Promise<T | null> {
  const base = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");
  const res = await request(`${base}${path}`);
  // 422 is an id that isn't an id at all, such as a mistyped address.
  if (!notRunning(res) && (res.status === 404 || res.status === 422)) return null;
  if (!res.ok || notRunning(res)) throw new Error(`API request failed: ${path} -> ${res.status}`);
  return res.json() as Promise<T>;
}

async function fetchJson<T>(path: string): Promise<T> {
  const body = await fetchOrNull<T>(path);
  if (body === null) throw new Error(`API refused the request: ${path}`);
  return body;
}

interface ApiJurisdiction {
  id: string;
  name: string;
  abbreviation: string | null;
  has_laws: boolean;
}

interface ApiRuling {
  id: string;
  case_name: string;
  case_citation: string;
  court: string;
  decision_date: string;
  impact_type: RulingType;
  explanation?: string | null;
  applies_to_current_version: boolean;
}

interface ApiSearchResponse {
  results: {
    code_node: LawLink;
    jurisdiction: { name: string };
    status: StatuteStatus;
    stated_start?: string | null;
    stated_end?: string | null;
    judicial_treatment: ApiRuling[];
    snippet: string | null;
    attribution: string | null;
    plain_language_summary: string | null;
  }[];
  has_more: boolean;
  // Absent from an API older than this page.
  searched_for?: string | null;
  named_place?: string | null;
}

interface ApiVersion {
  id: string;
  effective_date: string;
  effective_date_basis: "source" | "as_of_copy";
  end_date: string | null;
}

interface ApiLaw {
  code_node: LawLink & { source_url: string | null };
  jurisdiction: { id: string; name: string; abbreviation: string | null };
  ancestors: LawLink[];
  current_version:
    | (ApiVersion & {
        status: StatuteStatus;
        raw_text: string;
        end_reason: string | null;
        stated_start?: string | null;
        stated_end?: string | null;
        source: {
          name: string;
          publisher: string;
          is_official: boolean;
          url: string;
          attribution: string | null;
          retrieved_on: string | null;
          currency_note: string | null;
        } | null;
      })
    | null;
  is_current: boolean;
  plain_language_summary: { summary_text: string; reading_grade_level: number | null } | null;
  judicial_treatment: ApiRuling[];
  demographic_impact_annotations: {
    id: string;
    finding_text: string;
    source_name: string;
    source_url: string;
    source_year: number;
    population_studied: string;
  }[];
  related_laws: RelatedLaw[];
  same_citation?: (LawLink & { stated_start: string | null; stated_end: string | null })[];
}

interface ApiCoverageItem {
  jurisdiction_code: string;
  jurisdiction_name: string;
  corpus: CoverageItem["body"];
  status: CoverageItem["status"];
  loaded_sections: number;
  known_gaps: string | null;
  official_url: string | null;
  as_of: string | null;
  attribution: string | null;
}

const toLink = ({ id, citation, heading }: LawLink): LawLink => ({ id, citation, heading });

// Absent from an API older than this page.
const toStated = (v: { stated_start?: string | null; stated_end?: string | null }): StatedDates => ({
  statedStart: v.stated_start ?? null,
  statedEnd: v.stated_end ?? null,
});

const toVersion = (v: ApiVersion): LawVersion => ({
  id: v.id,
  startDate: v.effective_date,
  startDateIsOfficial: v.effective_date_basis === "source",
  endDate: v.end_date,
});

const toRuling = (r: ApiRuling): CourtRuling => ({
  id: r.id,
  caseName: r.case_name,
  caseCitation: r.case_citation,
  court: r.court,
  decisionDate: r.decision_date,
  type: r.impact_type,
  explanation: r.explanation ?? null,
  aboutCurrentText: r.applies_to_current_version,
});

export const realApiClient: LawExplainerApiClient = {
  async search({ query, topic, jurisdictionId, page }) {
    const offset = (page - 1) * SEARCH_PAGE_SIZE;
    if (offset > SEARCH_MAX_OFFSET) return { items: [], hasMore: false, searchedFor: null, namedPlace: null };
    const params = new URLSearchParams({ limit: String(SEARCH_PAGE_SIZE), offset: String(offset) });
    if (query) params.set("q", query);
    if (topic) params.set("topic", topic);
    if (jurisdictionId) params.set("jurisdiction", jurisdictionId);
    const data = await fetchJson<ApiSearchResponse>(`/search?${params}`);
    return {
      items: data.results.map((hit) => ({
        ...toLink(hit.code_node),
        jurisdictionName: hit.jurisdiction.name,
        excerpt: hit.plain_language_summary ?? hit.snippet ?? "",
        attribution: hit.attribution,
        status: hit.status,
        ...toStated(hit),
        rulings: hit.judicial_treatment.map(toRuling),
      })),
      hasMore: data.has_more && offset + SEARCH_PAGE_SIZE <= SEARCH_MAX_OFFSET,
      searchedFor: data.searched_for ?? null,
      namedPlace: data.named_place ?? null,
    };
  },

  async getJurisdictions() {
    const data = await fetchJson<ApiJurisdiction[]>("/jurisdictions");
    return data.map((j) => ({ id: j.id, name: j.name, abbreviation: j.abbreviation, hasLaws: j.has_laws }));
  },

  getTopics: () => fetchJson<TopicGroup[]>("/topics"),

  async getTopic(slug) {
    const topic = await fetchOrNull<TopicLaws>(`/topics/${encodeURIComponent(slug)}`);
    return topic && { ...topic, places: topic.places.map((p) => ({ ...p, laws: p.laws.map(toLink) })) };
  },

  async getCoverage() {
    const data = await fetchJson<{ items: ApiCoverageItem[] }>("/coverage");
    return data.items.map((i) => ({
      code: i.jurisdiction_code,
      place: i.jurisdiction_name,
      body: i.corpus,
      status: i.status,
      loadedSections: i.loaded_sections,
      knownGaps: i.known_gaps,
      officialUrl: i.official_url,
      asOf: i.as_of,
      attribution: i.attribution,
    }));
  },

  async getLaw(id, versionId) {
    const suffix = versionId ? `?version=${encodeURIComponent(versionId)}` : "";
    const law = await fetchOrNull<ApiLaw>(`/statute/${encodeURIComponent(id)}${suffix}`);
    if (!law) return null;
    const version = law.current_version;
    const summary = law.plain_language_summary;
    return {
      ...toLink(law.code_node),
      jurisdiction: law.jurisdiction,
      ancestors: law.ancestors.map(toLink),
      version: version && {
        ...toVersion(version),
        status: version.status,
        ...toStated(version),
        text: version.raw_text,
        isCurrent: law.is_current,
        droppedFromSource: version.end_reason === "absent_from_source",
        source: version.source && {
          name: version.source.name,
          publisher: version.source.publisher,
          isOfficial: version.source.is_official,
          url: version.source.url,
          attribution: version.source.attribution,
          copiedOn: version.source.retrieved_on,
          currencyNote: version.source.currency_note,
        },
      },
      summary: summary && { text: summary.summary_text, gradeLevel: summary.reading_grade_level },
      sourceUrl: law.code_node.source_url,
      rulings: law.judicial_treatment.map(toRuling),
      disparityFindings: law.demographic_impact_annotations.map((a) => ({
        id: a.id,
        findingText: a.finding_text,
        sourceName: a.source_name,
        sourceUrl: a.source_url,
        sourceYear: a.source_year,
        populationStudied: a.population_studied,
      })),
      relatedLaws: law.related_laws.map((r) => ({ ...toLink(r), direction: r.direction })),
      sameNumber: (law.same_citation ?? []).map((s) => ({ ...toLink(s), ...toStated(s) })),
    };
  },

  async getLawVersions(id) {
    return (await fetchJson<ApiVersion[]>(`/statute/${encodeURIComponent(id)}/history`)).map(toVersion);
  },

  async listCode(jurisdictionId, parentId, page) {
    const params = new URLSearchParams({
      depth: "1",
      limit: String(CODE_PAGE_SIZE + 1), // the extra one says whether there is another page
      offset: String((page - 1) * CODE_PAGE_SIZE),
    });
    if (parentId) params.set("parent", parentId);
    const nodes = await fetchJson<LawLink[]>(`/jurisdiction/${jurisdictionId}/code?${params}`);
    return { items: nodes.slice(0, CODE_PAGE_SIZE).map(toLink), hasMore: nodes.length > CODE_PAGE_SIZE };
  },
};
