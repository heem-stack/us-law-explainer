import type { Metadata } from "next";
import Form from "next/form";
import Link from "next/link";
import { Suspense } from "react";
import Loading from "@/app/loading";
import { ExternalLink } from "@/components/ExternalLink";
import { LawList, SearchHitList } from "@/components/LawList";
import { LocalLawStub } from "@/components/LocalLawStub";
import { Pager } from "@/components/Pager";
import { SearchBar } from "@/components/SearchBar";
import { TopicList } from "@/components/TopicList";
import { apiClient } from "@/lib/api/client";
import { TOPICS, type Jurisdiction, type Topic } from "@/lib/api/types";
import { looksLocal } from "@/lib/local-law";
import { pageParam, param, type SearchParams } from "@/lib/params";
import { findState, STATES } from "@/lib/us-states";

export const metadata: Metadata = { title: "Search | US Law Explainer" };

const LINK = "font-medium text-accent-600 underline underline-offset-2";
const H1 = "text-[32px] font-bold leading-[40px] text-ink-900";
const MAX_QUERY_CHARS = 300;

/** A place someone can search in: "us", or a state. */
interface Place {
  code: string;
  /** Reads well before "law": "federal", "Texas". */
  name: string;
  codeUrl?: string;
}

function findPlace(code: string): Place | undefined {
  if (code === "us") return { code, name: "federal" };
  const state = findState(code);
  return state && { code, name: state.name, codeUrl: state.codeUrl };
}

export default async function SearchPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const query = param(params.q).slice(0, MAX_QUERY_CHARS);
  const topic = TOPICS.find((t) => t === param(params.topic).toLowerCase());
  const placeCode = param(params.jurisdiction).toLowerCase();
  const place = findPlace(placeCode);
  const page = pageParam(params.page);

  let content: React.ReactNode;
  if (placeCode && !place) {
    // Something like ?jurisdiction=springfield.
    content = <LocalLawStub query={query || placeCode} />;
  } else if (query || topic) {
    content = <Results query={query} topic={query ? undefined : topic} place={place} page={page} />;
  } else if (place) {
    content = <Browse place={place} page={page} />;
  } else {
    content = (
      <>
        <h1 className={H1}>Search the law</h1>
        <p className="mt-2 text-ink-700">
          Type a question or a citation above, pick a topic below, or{" "}
          <Link href="/" className={LINK}>
            browse by state
          </Link>
          .
        </p>
        <div className="mt-8">
          <TopicList />
        </div>
      </>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="max-w-2xl">
        <SearchBar query={query} within={place} />
      </div>
      {/* The key makes a new search show "Loading" at once, not the old results. */}
      <Suspense key={[query, topic, placeCode, page].join("|")} fallback={<Loading />}>
        <div className="mt-8">{content}</div>
      </Suspense>
    </div>
  );
}

const lawsOf = (place: Place, jurisdictions: Jurisdiction[]) =>
  jurisdictions.find((j) => j.hasLaws && j.abbreviation?.toLowerCase() === place.code);

async function Results({
  query,
  topic,
  place,
  page,
}: {
  query: string;
  topic?: Topic;
  place?: Place;
  page: number;
}) {
  const jurisdictions = await apiClient.getJurisdictions();
  const jurisdiction = place && lawsOf(place, jurisdictions);
  // Searching everywhere instead would pass other places' laws off as this one's.
  const results =
    place && !jurisdiction
      ? null
      : await apiClient.search({ query: query || undefined, topic, jurisdictionId: jurisdiction?.id, page });

  return (
    <>
      <h1 className={H1}>
        {topic ? `Laws about ${topic}` : <>Results for &ldquo;{query}&rdquo;</>}
        {place && ` in ${place.name} law`}
      </h1>
      <PlaceFilter query={query} topic={topic} place={place} jurisdictions={jurisdictions} />

      {query && looksLocal(query) && (
        <p className="mt-4 rounded-md border border-border-subtle bg-surface-2 p-4 text-ink-700">
          Looking for a county or city law? We only have federal and state law.{" "}
          <Link href="/local-law" className={LINK}>
            See where to find local law
          </Link>
          .
        </p>
      )}

      {results === null ? (
        <NotLoaded place={place!} />
      ) : results.items.length > 0 ? (
        <SearchHitList hits={results.items} />
      ) : (
        <p className="mt-4 text-ink-700">
          {page > 1 ? "There are no more results." : "We found no matching law here. That does not mean there isn't one."}{" "}
          Try different words, or{" "}
          <Link href="/" className={LINK}>
            browse by state or topic
          </Link>
          .
        </p>
      )}
      <Pager
        path="/search"
        params={{ q: query, topic, jurisdiction: place?.code }}
        page={page}
        hasMore={results?.hasMore ?? false}
      />
    </>
  );
}

/** Repeats the same search in one place, or everywhere. */
function PlaceFilter({
  query,
  topic,
  place,
  jurisdictions,
}: {
  query: string;
  topic?: Topic;
  place?: Place;
  jurisdictions: Jurisdiction[];
}) {
  const covered = new Set(jurisdictions.filter((j) => j.hasLaws).map((j) => j.abbreviation));
  return (
    <Form action="/search" className="mt-4 flex flex-wrap items-center gap-2 text-[14px]">
      <input type="hidden" name={topic ? "topic" : "q"} value={topic ?? query} />
      <label htmlFor="place" className="font-medium text-ink-900">
        Show laws from
      </label>
      <select
        key={place?.code}
        id="place"
        name="jurisdiction"
        defaultValue={place?.code ?? ""}
        className="h-9 rounded-md border border-border-strong bg-surface-0 px-2 text-ink-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
      >
        <option value="">Everywhere we cover</option>
        {covered.has("US") && <option value="us">Federal law</option>}
        {STATES.filter((s) => covered.has(s.code) || s.code.toLowerCase() === place?.code).map((s) => (
          <option key={s.code} value={s.code.toLowerCase()}>
            {s.name}
          </option>
        ))}
      </select>
      <button
        type="submit"
        className="h-9 rounded-md border border-border-strong bg-surface-0 px-3 font-medium text-ink-900 hover:bg-surface-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
      >
        Show
      </button>
    </Form>
  );
}

async function Browse({ place, page }: { place: Place; page: number }) {
  const jurisdiction = lawsOf(place, await apiClient.getJurisdictions());
  const contents = jurisdiction && (await apiClient.listCode(jurisdiction.id, null, page));
  return (
    <>
      <h1 className={H1}>Browsing {place.name} law</h1>
      {!contents ? (
        <NotLoaded place={place} />
      ) : contents.items.length > 0 ? (
        <LawList laws={contents.items} />
      ) : (
        <p className="mt-4 text-ink-700">There is nothing more on this page.</p>
      )}
      <Pager
        path="/search"
        params={{ jurisdiction: place.code }}
        page={page}
        hasMore={contents ? contents.hasMore : false}
      />
    </>
  );
}

function NotLoaded({ place }: { place: Place }) {
  return (
    <p className="mt-4 text-ink-700">
      We don&apos;t have {place.name} law yet.{" "}
      {place.codeUrl && (
        <>
          You can read it on{" "}
          <ExternalLink href={place.codeUrl}>the website where {place.name} publishes its laws</ExternalLink>, or{" "}
        </>
      )}
      <Link href="/" className={LINK}>
        pick another place
      </Link>
      .
    </p>
  );
}
