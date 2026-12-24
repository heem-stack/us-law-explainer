import Link from "next/link";
import { apiClient } from "@/lib/api/client";
import type { Topic } from "@/lib/api/types";
import { SearchBar } from "@/components/SearchBar";
import { StatuteCard } from "@/components/StatuteCard";
import { LocalLawStub } from "@/components/LocalLawStub";
import { stateNameForCode } from "@/lib/us-states";

export const metadata = {
  title: "Search results | US Law Explainer",
};

const VALID_TOPICS: Topic[] = ["voting", "school", "work", "family", "police"];

interface SearchPageProps {
  searchParams: Promise<{ q?: string; jurisdiction?: string; topic?: string }>;
}

export default async function SearchPage({ searchParams }: SearchPageProps) {
  const params = await searchParams;
  const query = params.q ?? "";
  const jurisdictionParam = params.jurisdiction?.toLowerCase();
  const topicParam = params.topic?.toLowerCase();
  const topic = VALID_TOPICS.includes(topicParam as Topic) ? (topicParam as Topic) : undefined;

  // Federal + state only for MVP: any jurisdiction code we don't recognize
  // as "us" or a state is treated as a local (county/city) lookup.
  const jurisdictionId =
    jurisdictionParam === "us" ? "us" : jurisdictionParam && stateNameForCode(jurisdictionParam) ? jurisdictionParam : undefined;
  const jurisdictionIsUnrecognizedLocal = Boolean(jurisdictionParam) && !jurisdictionId;

  const { results, isLocalLawQuery } = await apiClient.search(query, { jurisdictionId, topic });
  const showLocalStub = isLocalLawQuery || jurisdictionIsUnrecognizedLocal;

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="max-w-2xl">
        <SearchBar initialQuery={query} />
      </div>

      <div className="mt-8">
        {showLocalStub ? (
          <LocalLawStub query={query || jurisdictionParam} />
        ) : (
          <>
            <h1 className="text-[32px] font-bold leading-[40px] text-ink-900">
              {results.length} result{results.length === 1 ? "" : "s"}
              {query && <> for &ldquo;{query}&rdquo;</>}
              {jurisdictionId === "us" && <> in federal law</>}
              {jurisdictionId && jurisdictionId !== "us" && <> in {stateNameForCode(jurisdictionId)}</>}
              {topic && <> about {topic}</>}
            </h1>

            {results.length === 0 ? (
              <p className="mt-4 text-ink-700">
                No statutes matched that search in our sample data yet. Try a different word, or browse by{" "}
                <Link href="/" className="font-medium text-accent-600 underline underline-offset-2">
                  jurisdiction or topic
                </Link>
                .
              </p>
            ) : (
              <ul className="mt-4 space-y-4">
                {results.map((statute) => (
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
