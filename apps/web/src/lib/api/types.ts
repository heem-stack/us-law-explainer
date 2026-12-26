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
  /** Which part of the law it covers and what it means, in plain words. */
  explanation: string | null;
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

/** A topic with a page of its own: the main law on it in each place. */
export interface TopicLink {
  slug: string;
  title: string;
}

export interface TopicGroup {
  title: string;
  topics: TopicLink[];
}

export interface TopicLaws extends TopicLink {
  group: string;
  /** What the reader must know that the laws' own words don't say. */
  note: string | null;
  /** Federal first, then the states we hold a law for. */
  places: { place: string; laws: LawLink[] }[];
}

export interface LawLink {
  id: string;
  citation: string;
  heading: string | null;
}

export interface RelatedLaw extends LawLink {
  direction: "outgoing" | "incoming";
}

/** The day the law's own words say it starts or stops applying, if they say one. */
export interface StatedDates {
  statedStart: string | null;
  statedEnd: string | null;
}

/** Another section that the code prints under the same number. */
export interface SameNumber extends LawLink, StatedDates {}

export interface SearchHit extends LawLink, StatedDates {
  jurisdictionName: string;
  excerpt: string;
  /** The credit the source of this text asks for. Show it with the results. */
  attribution: string | null;
  status: StatuteStatus;
  rulings: CourtRuling[];
}

export interface LawVersion {
  id: string;
  startDate: string;
  /**
   * False when `startDate` is only the day the text was copied, because the
   * source gives no date. Never call that the day a law took effect.
   */
  startDateIsOfficial: boolean;
  endDate: string | null;
}

/** Where a text was copied from. */
export interface LawSource {
  name: string;
  publisher: string;
  isOfficial: boolean;
  url: string;
  attribution: string | null;
  copiedOn: string | null;
  currencyNote: string | null;
}

export interface CurrentText extends LawVersion, StatedDates {
  status: StatuteStatus;
  text: string;
  isCurrent: boolean;
  /** The newest copy of the code no longer has this law. That is not proof of a repeal. */
  droppedFromSource: boolean;
  source: LawSource | null;
}

/** What we hold of one body of law in one place. */
export interface CoverageItem {
  /** The credit the source's license asks for. */
  attribution: string | null;
  code: string;
  place: string;
  body: "constitution" | "statutes" | "regulations";
  status: "complete" | "partial" | "missing";
  loadedSections: number;
  knownGaps: string | null;
  officialUrl: string | null;
  asOf: string | null;
}

export interface Law extends LawLink {
  jurisdiction: { name: string; abbreviation: string | null; id: string };
  /** The titles and chapters above this one, outermost first. */
  ancestors: LawLink[];
  /** Null for a title or chapter, which holds laws but has no text itself. */
  version: CurrentText | null;
  summary: { text: string; gradeLevel: number | null } | null;
  sourceUrl: string | null;
  rulings: CourtRuling[];
  disparityFindings: DisparityFinding[];
  relatedLaws: RelatedLaw[];
  sameNumber: SameNumber[];
}

export interface Page<T> {
  items: T[];
  hasMore: boolean;
}

export interface SearchResults extends Page<SearchHit> {
  /** The query with its typing slips mended, when that is what was searched. */
  searchedFor: string | null;
  /** The place the query itself names. With no jurisdictionId, only its laws were searched, plus the main federal laws on the topic. */
  namedPlace: string | null;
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
  search(request: SearchRequest): Promise<SearchResults>;
  getJurisdictions(): Promise<Jurisdiction[]>;
  getCoverage(): Promise<CoverageItem[]>;
  getTopics(): Promise<TopicGroup[]>;
  /** Null when there is no such topic. */
  getTopic(slug: string): Promise<TopicLaws | null>;
  /** Null when there is no such law or version. Throws when the API fails. */
  getLaw(id: string, versionId?: string): Promise<Law | null>;
  /** Newest first. */
  getLawVersions(id: string): Promise<LawVersion[]>;
  /** One level of a code: its top level, or what is inside `parentId`. */
  listCode(jurisdictionId: string, parentId: string | null, page: number): Promise<Page<LawLink>>;
}
