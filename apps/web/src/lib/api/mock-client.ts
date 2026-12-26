import { SAMPLE_JURISDICTIONS, SAMPLE_LAWS, type SampleLaw } from "./mock-data";
import type { CourtRuling, LawExplainerApiClient, LawVersion } from "./types";

const wordsOf = (text: string) => text.toLowerCase().match(/[a-z0-9§.]+/g) ?? [];

function matches(law: SampleLaw, query: string): boolean {
  const words = new Set(wordsOf([law.citation, law.heading, law.summary, law.text, ...law.topics].join(" ")));
  const wanted = wordsOf(query).filter((w) => w.length > 3);
  return (
    law.citation.toLowerCase().includes(query.toLowerCase()) ||
    (wanted.length > 0 && wanted.filter((w) => words.has(w)).length >= Math.min(2, wanted.length))
  );
}

const rulingsOf = (law: SampleLaw): CourtRuling[] =>
  law.strikeDown ? [{ id: law.id, ...law.strikeDown, type: "struck_down_whole", explanation: null, aboutCurrentText: true }] : [];

const versionOf = (law: SampleLaw): LawVersion => ({
  id: law.id,
  startDate: law.startDate,
  startDateIsOfficial: true,
  endDate: null,
});

export const mockApiClient: LawExplainerApiClient = {
  async search({ query, topic, jurisdictionId }) {
    const found = SAMPLE_LAWS.filter(
      (law) =>
        (!jurisdictionId || law.jurisdiction.id === jurisdictionId) &&
        (!topic || law.topics.includes(topic)) &&
        (!query || matches(law, query)),
    );
    return {
      items: found.map((law) => ({
        id: law.id,
        citation: law.citation,
        heading: law.heading,
        jurisdictionName: law.jurisdiction.name,
        excerpt: law.summary,
        attribution: null,
        status: "active",
        statedStart: null,
        statedEnd: null,
        rulings: rulingsOf(law),
      })),
      hasMore: false,
      searchedFor: null,
      namedPlace: null,
    };
  },

  async getJurisdictions() {
    return SAMPLE_JURISDICTIONS.map((j) => ({ ...j, hasLaws: true }));
  },

  async getCoverage() {
    return []; // a few samples are not a body of law
  },

  async getTopics() {
    return []; // nor enough for a list of topics
  },

  async getTopic() {
    return null;
  },

  async getLaw(id, versionId) {
    const law = SAMPLE_LAWS.find((l) => l.id === id);
    if (!law || (versionId && versionId !== law.id)) return null;
    return {
      id: law.id,
      citation: law.citation,
      heading: law.heading,
      jurisdiction: law.jurisdiction,
      ancestors: [],
      version: {
        ...versionOf(law),
        status: "active",
        statedStart: null,
        statedEnd: null,
        text: law.text,
        isCurrent: true,
        droppedFromSource: false,
        source: null,
      },
      summary: { text: law.summary, gradeLevel: law.gradeLevel },
      sourceUrl: law.sourceUrl,
      rulings: rulingsOf(law),
      disparityFindings: law.disparityFindings ?? [],
      relatedLaws: [],
      sameNumber: [],
    };
  },

  async getLawVersions(id) {
    return SAMPLE_LAWS.filter((l) => l.id === id).map(versionOf);
  },

  async listCode(jurisdictionId, parentId) {
    const laws = parentId ? [] : SAMPLE_LAWS.filter((l) => l.jurisdiction.id === jurisdictionId);
    return { items: laws.map(({ id, citation, heading }) => ({ id, citation, heading })), hasMore: false };
  },
};
