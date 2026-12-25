/**
 * What pages know about the law. Mirrors the endpoints in
 * apps/api/README.md; real-client.ts does the translation.
 *
 * Only reviewed content exists here. An unreviewed summary or an unverified
 * court ruling never leaves the API, so there is no "pending" variant.
 */

export interface Jurisdiction {
  id: string;
  name: string;
  abbreviation: string | null;
  /** False when nothing is loaded for this place yet. */
  hasLaws: boolean;
}

/** `active` and `amended` both mean the law is still on the books. */
export type StatuteStatus = "active" | "amended" | "repealed" | "superseded";

export type RulingType = "struck_down_whole" | "struck_down_in_part" | "upheld" | "narrowed";

/**
 * A verified court ruling on a law. Kept apart from StatuteStatus on purpose:
 * a law can be on the books and struck down at the same time.
 */
export interface CourtRuling {
  id: string;
  caseName: string;
  caseCitation: string;
  court: string;
  decisionDate: string;
  type: RulingType;
  /** False when the court was looking at an earlier text of this law. */
  aboutCurrentText: boolean;
}

/** A curated, cited finding. Never written by AI, never a score. */
export interface DisparityFinding {
  id: string;
  findingText: string;
  sourceName: string;
  sourceUrl: string;
  sourceYear: number;
  populationStudied: string;
}

export const TOPICS = ["voting", "school", "work", "family", "police"] as const;
export type Topic = (typeof TOPICS)[number];

export interface LawLink {
  id: string;
  citation: string;
  heading: string | null;
}

export interface RelatedLaw extends LawLink {
  direction: "outgoing" | "incoming";
}

export interface SearchHit extends LawLink {
  jurisdictionName: string;
  excerpt: string;
  status: StatuteStatus;
  rulings: CourtRuling[];
}

export interface LawVersion {
  id: string;
  startDate: string;
  endDate: string | null;
}

export interface Law extends LawLink {
  jurisdiction: { name: string; abbreviation: string | null; id: string };
  /** The titles and chapters above this one, outermost first. */
  ancestors: LawLink[];
  /** Null for a title or chapter, which holds laws but has no text itself. */
  version: (LawVersion & { status: StatuteStatus; text: string; isCurrent: boolean }) | null;
  summary: { text: string; gradeLevel: number | null } | null;
  sourceUrl: string | null;
  rulings: CourtRuling[];
  disparityFindings: DisparityFinding[];
  relatedLaws: RelatedLaw[];
}

export interface Page<T> {
  items: T[];
  hasMore: boolean;
}

export interface SearchRequest {
  /** Exactly one of `query` and `topic`. */
  query?: string;
  topic?: Topic;
  jurisdictionId?: string;
  /** From 1. */
  page: number;
}

export interface LawExplainerApiClient {
  search(request: SearchRequest): Promise<Page<SearchHit>>;
  getJurisdictions(): Promise<Jurisdiction[]>;
  /** Null when there is no such law or version. Throws when the API fails. */
  getLaw(id: string, versionId?: string): Promise<Law | null>;
  /** Newest first. */
  getLawVersions(id: string): Promise<LawVersion[]>;
  /** One level of a code: its top level, or what is inside `parentId`. */
  listCode(jurisdictionId: string, parentId: string | null, page: number): Promise<Page<LawLink>>;
}
