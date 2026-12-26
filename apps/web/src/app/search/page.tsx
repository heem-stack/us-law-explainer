import type { Metadata } from "next";
import Form from "next/form";
import Link from "next/link";
import { cache, Suspense } from "react";
import Loading from "@/components/Loading";
import { ExternalLink } from "@/components/ExternalLink";
import { LawList, SearchHitList } from "@/components/LawList";
import { LocalLawStub } from "@/components/LocalLawStub";
import { Pager } from "@/components/Pager";
import { SearchBar } from "@/components/SearchBar";
import { TOPIC_DESCRIPTIONS, TopicList } from "@/components/TopicList";
import { apiClient } from "@/lib/api/client";
import { TOPICS, type Jurisdiction, type Topic } from "@/lib/api/types";
import { looksLocal } from "@/lib/local-law";
import { href, pageParam, param, type SearchParams } from "@/lib/params";
import { pageMetadata } from "@/lib/seo";
import { findState, STATES, territoryIn } from "@/lib/us-states";

const MAX_QUERY_CHARS = 300;

// The list of places only changes when laws are loaded, so it is asked for once
// every ten minutes, not before every search. It says nothing about who
// searched, or for what.
const PLACES_LAST_MS = 10 * 60 * 1000;
let places: { until: number; list: Jurisdiction[] } | undefined;

// One request for both the page and what it tells search engines.
const getJurisdictions = cache(async () => {
  if (!places || Date.now() > places.until) {
    places = { until: Date.now() + PLACES_LAST_MS, list: await apiClient.getJurisdictions() };
  }
  return places.list;
});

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

function placeNamed(name: string | null | undefined): Place | undefined {
  const code = name === "United States" ? "us" : STATES.find((s) => s.name === name)?.code.toLowerCase();
  return code ? findPlace(code) : undefined;
}

async function readParams(searchParams: SearchParams) {
  const params = await searchParams;
  const placeCode = param(params.jurisdiction).toLowerCase();
  return {
    query: param(params.q).slice(0, MAX_QUERY_CHARS),
    topic: TOPICS.find((t) => t === param(params.topic).toLowerCase()),
    placeCode,
    place: findPlace(placeCode),
    page: pageParam(params.page),
  };
}

/** Search engines may list each place's and each topic's page. They may not
 * list what people typed, or the many ways to combine a topic and a place. */
export async function generateMetadata({ searchParams }: { searchParams: SearchParams }): Promise<Metadata> {
  const { query, topic, placeCode, place, page } = await readParams(searchParams);
  const suffix = page > 1 ? `, page ${page}` : "";
  if (topic && !query && !placeCode) {
    return pageMetadata({
      title: `Laws about ${topic}${suffix}`,
      description: `Federal and state laws about ${topic}. ${TOPIC_DESCRIPTIONS[topic]} Read each law's own words and see where they came from.`,
      path: href("/search", { topic, page: page > 1 ? page : undefined }),
    });
  }
  if (place && !query && !topic) {
    const federal = place.code === "us";
    return pageMetadata({
      title: (federal ? "Federal law: Constitution, U.S. Code and regulations" : `${place.name} laws: browse the code and read each section`) + suffix,
      description: `Browse ${place.name} law from its largest parts down to each section. Read the law's own words and see where they came from. Free.`,
      path: href("/search", { jurisdiction: place.code, page: page > 1 ? page : undefined }),
      index: lawsOf(place, await getJurisdictions()) !== undefined,
    });
  }
  return pageMetadata({
    title: query ? `Results for “${query}”` : topic ? `Laws about ${topic} in ${place?.name ?? placeCode} law` : "Search the law",
    description: "Search U.S. federal and state law by question or citation.",
    path: "/search",
    index: false,
  });
}

export default async function SearchPage({ searchParams }: { searchParams: SearchParams }) {
  const { query, topic, placeCode, place, page } = await readParams(searchParams);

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
        <h1 className="title-page">Search the law</h1>
        <p className="mt-3 text-[18px] leading-[28px]">
          Type a question or a citation above, pick a topic below, or{" "}
          <Link href="/#places" className="link">
            browse by place
          </Link>
          .
        </p>
        <TopicList />
      </>
    );
  }

  return (
    <>
      <div className="border-b border-border-subtle bg-surface-1">
        <div className="wrap py-6 sm:py-8">
          <div className="max-w-3xl">
            <SearchBar query={query} within={place} />
          </div>
        </div>
      </div>
      {/* The key makes a new search show "Loading" at once, not the old results. */}
      <Suspense key={[query, topic, placeCode, page].join("|")} fallback={<Loading />}>
        <div className="wrap pt-8 sm:pt-10">{content}</div>
      </Suspense>
    </>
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
  const search = (jurisdictionId?: string) =>
    apiClient.search({ query: query || undefined, topic, jurisdictionId, page });
  const [jurisdictions, everywhere] = await Promise.all([getJurisdictions(), place ? null : search()]);
  const jurisdiction = place && lawsOf(place, jurisdictions);
  // Searching everywhere instead would pass other places' laws off as this one's.
  const results = jurisdiction ? await search(jurisdiction.id) : everywhere;
  const named = placeNamed(results?.namedPlace);
  const withFederal = named?.code !== "us" && results?.items.some((hit) => hit.jurisdictionName === "United States");
  const territory = territoryIn(query);

  return (
    <>
      <h1 className="title-page">
        {topic ? `Laws about ${topic}` : <>Results for &ldquo;{query}&rdquo;</>}
        {place && ` in ${place.name} law`}
      </h1>
      <PlaceFilter query={query} topic={topic} place={place} jurisdictions={jurisdictions} />

      {results?.searchedFor && (
        <p className="mt-6 text-[18px] leading-[28px]">
          We searched for <strong>{results.searchedFor}</strong>.
        </p>
      )}
      {named && !place && (
        <p className="mt-6 max-w-4xl">
          Your search names a place, so we searched {named.name} law
          {withFederal ? " and the main federal law on the topic" : " only"}.
        </p>
      )}
      {named && place && named.code !== place.code && (
        <p className="mt-6 max-w-4xl bg-surface-2 p-4">
          We only searched {place.name} law, but your search names another place.{" "}
          <Link href={href("/search", { q: query, jurisdiction: named.code })} className="link">
            Search {named.name} law instead
          </Link>
          .
        </p>
      )}
      {territory && (
        <p className="mt-6 max-w-4xl bg-surface-2 p-4">
          We don&apos;t have {territory}&apos;s own laws yet. Any results here are from other places.
        </p>
      )}

      {query && looksLocal(query) && (
        <p className="mt-6 max-w-4xl bg-surface-2 p-4">
          Looking for a county or city law? We only have federal and state law.{" "}
          <Link href="/local-law" className="link">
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
        <p className="mt-6 max-w-[62ch] text-[18px] leading-[28px]">
          {page > 1 ? "There are no more results." : "We found no matching law here. That does not mean there isn't one."}{" "}
          Try different words, or{" "}
          <Link href="/" className="link">
            browse by place or topic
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
    <Form action="/search" className="mt-5 flex flex-wrap items-center gap-2">
      <input type="hidden" name={topic ? "topic" : "q"} value={topic ?? query} />
      <label htmlFor="place" className="w-full font-semibold text-ink-900 sm:w-auto">
        Show laws from
      </label>
      <select
        key={place?.code}
        id="place"
        name="jurisdiction"
        defaultValue={place?.code ?? ""}
        className="h-11 min-w-0 flex-1 sm:flex-none rounded-sm border border-border-strong bg-surface-0 px-3 text-ink-900"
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
        className="btn-secondary"
      >
        Show
      </button>
    </Form>
  );
}

async function Browse({ place, page }: { place: Place; page: number }) {
  const jurisdiction = lawsOf(place, await getJurisdictions());
  const contents = jurisdiction && (await apiClient.listCode(jurisdiction.id, null, page));
  return (
    <>
      <h1 className="title-page">Browsing {place.name} law</h1>
      {!contents ? (
        <NotLoaded place={place} />
      ) : contents.items.length > 0 ? (
        <LawList laws={contents.items} />
      ) : (
        <p className="mt-6 max-w-[62ch] text-[18px] leading-[28px]">There is nothing more on this page.</p>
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
    <p className="mt-6 max-w-[62ch] text-[18px] leading-[28px]">
      We don&apos;t have {place.name} law yet.{" "}
      {place.codeUrl && (
        <>
          You can read it on{" "}
          <ExternalLink href={place.codeUrl}>the website where {place.name} publishes its laws</ExternalLink>, or{" "}
        </>
      )}
      <Link href="/" className="link">
        pick another place
      </Link>
      .
    </p>
  );
}
