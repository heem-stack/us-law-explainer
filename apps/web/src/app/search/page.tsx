import Link from "next/link";
import { apiClient } from "@/lib/api/client";
import type { CodeTreeNode, Jurisdiction, SearchResult, Topic } from "@/lib/api/types";
import { SearchBar } from "@/components/SearchBar";
import { StatuteCard } from "@/components/StatuteCard";
import { LocalLawStub } from "@/components/LocalLawStub";
import { CodeTreeBrowser } from "@/components/CodeTreeBrowser";
import { ApiErrorNotice } from "@/components/ApiErrorNotice";
import { stateNameForCode } from "@/lib/us-states";

export const metadata = {
  title: "Search results | US Law Explainer",
};

const VALID_TOPICS: Topic[] = ["voting", "school", "work", "family", "police"];

interface SearchPageProps {
  searchParams: Promise<{ q?: string; jurisdiction?: string; topic?: string }>;
}

/** Case-insensitive match on Jurisdiction.abbreviation ("us"/"US", "tx"/"TX", ...). */
function resolveJurisdiction(code: string, jurisdictions: Jurisdiction[]): Jurisdiction | undefined {
  return jurisdictions.find((j) => j.abbreviation?.toLowerCase() === code.toLowerCase());
}

export default async function SearchPage({ searchParams }: SearchPageProps) {
  const params = await searchParams;
  const query = (params.q ?? "").trim();
  const jurisdictionParam = params.jurisdiction?.toLowerCase();
  const topicParam = params.topic?.toLowerCase();
  const topic = VALID_TOPICS.includes(topicParam as Topic) ? (topicParam as Topic) : undefined;

  // Federal + state only for MVP (docs/mvp-tech-spec.md §1.2): "us" or any
  // real state abbreviation is a valid jurisdiction code, whether or not
  // the backend has ingested data for it yet. Anything else (a county/city
  // name) routes to the local-law stub instead of a nonexistent result set.
  const jurisdictionCodeValid = jurisdictionParam === "us" || Boolean(jurisdictionParam && stateNameForCode(jurisdictionParam));
  const jurisdictionIsUnrecognizedLocal = Boolean(jurisdictionParam) && !jurisdictionCodeValid;

  if (jurisdictionIsUnrecognizedLocal) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <div className="max-w-2xl">
          <SearchBar initialQuery={query} />
        </div>
        <div className="mt-8">
          <LocalLawStub query={query || jurisdictionParam} />
        </div>
      </div>
    );
  }

  // A jurisdiction click with no search text is a *browse*, not a search:
  // there's no query to rank against, so this renders the jurisdiction's
  // real code tree (GET /jurisdiction/:id/code) instead of calling
  // `search` with an empty query, which the real API rejects outright
  // (found live: a 422 from an empty `q` crashed this whole page before
  // this fix, since nothing here caught the thrown error).
  if (!query && jurisdictionCodeValid && jurisdictionParam) {
    let jurisdictions: Jurisdiction[] = [];
    let codeTree: CodeTreeNode[] | null = null;
    let loadError = false;
    try {
      jurisdictions = await apiClient.getJurisdictions();
      const jurisdiction = resolveJurisdiction(jurisdictionParam, jurisdictions);
      codeTree = jurisdiction ? await apiClient.getJurisdictionCode(jurisdiction.id) : [];
    } catch (err) {
      console.error("[search] failed to load jurisdiction code tree:", err);
      loadError = true;
    }

    const label = jurisdictionParam === "us" ? "federal law" : stateNameForCode(jurisdictionParam);

    return (
      <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <div className="max-w-2xl">
          <SearchBar initialQuery={query} />
        </div>
        <div className="mt-8">
          <h1 className="text-[32px] font-bold leading-[40px] text-ink-900">Browsing {label}</h1>
          {loadError || codeTree === null ? (
            <div className="mt-4">
              <ApiErrorNotice />
            </div>
          ) : (
            <CodeTreeBrowser nodes={codeTree} />
          )}
        </div>
      </div>
    );
  }

  // Topic-only browsing (no search text, no jurisdiction): the live API
  // doesn't yet support filtering by topic (see app/routes/search.py),
  // so rather than silently ignore the topic or crash on an empty `q`,
  // say so honestly and point at a real next step.
  if (!query && topic && !jurisdictionParam) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <div className="max-w-2xl">
          <SearchBar initialQuery={query} />
        </div>
        <div className="mt-8 rounded-md border border-border-subtle bg-surface-1 p-6">
          <h1 className="text-[24px] font-bold leading-[32px] text-ink-900">
            Browsing by topic isn&apos;t available yet
          </h1>
          <p className="mt-2 text-ink-700">
            Search doesn&apos;t yet filter by topic on its own. Try searching for a word related to{" "}
            <strong>{topic}</strong> instead, or{" "}
            <Link href="/" className="font-medium text-accent-600 underline underline-offset-2">
              browse by jurisdiction
            </Link>
            .
          </p>
        </div>
      </div>
    );
  }

  let searchResult: SearchResult | null = null;
  let loadError = false;
  try {
    let jurisdictionId: string | undefined;
    if (jurisdictionParam && jurisdictionCodeValid) {
      const jurisdictions = await apiClient.getJurisdictions();
      jurisdictionId = resolveJurisdiction(jurisdictionParam, jurisdictions)?.id;
    }
    searchResult = await apiClient.search(query, { jurisdictionId, topic });
  } catch {
    loadError = true;
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="max-w-2xl">
        <SearchBar initialQuery={query} />
      </div>

      <div className="mt-8">
        {loadError || !searchResult ? (
          <ApiErrorNotice />
        ) : searchResult.isLocalLawQuery ? (
          <LocalLawStub query={query} />
        ) : (
          <>
            <h1 className="text-[32px] font-bold leading-[40px] text-ink-900">
              {searchResult.results.length} result{searchResult.results.length === 1 ? "" : "s"}
              {query && <> for &ldquo;{query}&rdquo;</>}
              {jurisdictionParam === "us" && <> in federal law</>}
              {jurisdictionParam && jurisdictionParam !== "us" && <> in {stateNameForCode(jurisdictionParam)}</>}
              {topic && <> about {topic}</>}
            </h1>

            {searchResult.results.length === 0 ? (
              <p className="mt-4 text-ink-700">
                No statutes matched that search in our sample data yet. Try a different word, or browse by{" "}
                <Link href="/" className="font-medium text-accent-600 underline underline-offset-2">
                  jurisdiction or topic
                </Link>
                .
              </p>
            ) : (
              <ul className="mt-4 space-y-4">
                {searchResult.results.map((statute) => (
                  <StatuteCard key={statute.id} statute={statute} />
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </div>
  );
}
