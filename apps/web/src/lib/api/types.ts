/**
 * Frontend-facing types for the Law Explainer API.
 *
 * These mirror the database schema and endpoints documented in
 * docs/mvp-tech-spec.md §4 (schema) and §8 (API layer), and in
 * apps/api/README.md. The backend is being built concurrently by another
 * workstream, so this file is the contract the frontend builds against —
 * swap `client.ts`'s implementation for a real `fetch` client without
 * touching any page or component.
 *
 * Only data that has already passed the human-review gates in
 * docs/mvp-tech-spec.md §6 is ever represented here: an unreviewed
 * AI-drafted summary or an unverified case impact must never reach the
 * frontend, so these types have no "pending"/"unverified" variants.
 */

export type JurisdictionLevel = "federal" | "state";

export interface Jurisdiction {
  id: string;
  level: JurisdictionLevel;
  name: string;
  abbreviation: string | null;
}

export type StatuteStatus = "active" | "amended" | "repealed" | "superseded";

export type CaseImpactType =
  | "struck_down_whole"
  | "struck_down_in_part"
  | "upheld"
  | "narrowed";

/**
 * A human-verified judicial treatment of a statute. Kept separate from
 * `StatuteStatus` on purpose: a statute can be "active" (never repealed by
 * the legislature) and simultaneously "struck_down_whole" by a court — the
 * "zombie law" state described in docs/research-report.md.
 */
export interface CaseImpact {
  caseName: string;
  caseCitation: string;
  court: string;
  decisionDate: string; // ISO date
  impactType: CaseImpactType;
}

/** The legal-status badge shown on a statute: a fact, sourced to a court holding. */
export interface LegalStatus {
  statuteStatus: StatuteStatus;
  /** Present only when a human-verified case impact exists for this statute. */
  caseImpact: CaseImpact | null;
}

export type DisparityDimension =
  | "race"
  | "ethnicity"
  | "gender"
  | "age"
  | "geography";

/**
 * A single curated, cited disparity finding. Never AI-generated in the MVP
 * (docs/mvp-tech-spec.md §6.3) — editorial staff transcribe these from named
 * published sources. source_name/source_url/source_year/population_studied
 * must always be rendered next to the finding, never detached from it.
 */
export interface DisparityFinding {
  id: string;
  dimension: DisparityDimension;
  findingText: string;
  sourceName: string;
  sourceUrl: string;
  sourceYear: number;
  populationStudied: string;
}

export type Topic = "voting" | "school" | "work" | "family" | "police";

export interface StatuteSummary {
  id: string;
  citation: string;
  heading: string;
  jurisdiction: Jurisdiction;
  /** Short excerpt of the plain-language summary, for result lists. */
  snippet: string;
  topics: Topic[];
  legalStatus: LegalStatus;
}

export interface StatuteDetail extends StatuteSummary {
  /** Human-reviewed, 4th-6th grade reading level (docs/mvp-tech-spec.md §6.1). */
  plainLanguageSummary: string;
  readingGradeLevel: number;
  /** The original statute text, offered via the reading-level toggle. */
  originalText: string;
  sourceUrl: string;
  effectiveDate: string;
  disparityFindings: DisparityFinding[];
}

export interface SearchResult {
  query: string;
  /** True when the query looks like a county/city lookup, out of scope for MVP. */
  isLocalLawQuery: boolean;
  results: StatuteSummary[];
}

/**
 * One node of a jurisdiction's hierarchical code tree (title/chapter/
 * section), per `GET /jurisdiction/:id/code` (docs/mvp-tech-spec.md §8).
 * Used for browsing a jurisdiction with no search text — e.g. clicking a
 * state on the home page — which is a different operation from `search`:
 * there's no query to rank against, so the backend returns the real code
 * structure instead of ranked StatuteSummary hits.
 */
export interface CodeTreeNode {
  id: string;
  nodeType: string;
  citation: string;
  heading: string;
  sortOrder: number | null;
  children: CodeTreeNode[];
}

export interface LawExplainerApiClient {
  search(query: string, filters?: { jurisdictionId?: string; topic?: Topic }): Promise<SearchResult>;
  getJurisdictions(): Promise<Jurisdiction[]>;
  getStatute(id: string): Promise<StatuteDetail | null>;
  /** Browse a jurisdiction's full code tree — no search text involved. */
  getJurisdictionCode(jurisdictionId: string): Promise<CodeTreeNode[]>;
}
