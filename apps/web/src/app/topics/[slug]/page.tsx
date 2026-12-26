import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { apiClient } from "@/lib/api/client";
import type { TopicLaws } from "@/lib/api/types";
import { href } from "@/lib/params";
import { pageMetadata } from "@/lib/seo";
import { STATES } from "@/lib/us-states";

type Props = { params: Promise<{ slug: string }> };

// One request for both the page and what it tells search engines.
const getTopic = cache(async (slug: string): Promise<TopicLaws> => (await apiClient.getTopic(slug)) ?? notFound());

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug, title } = await getTopic((await params).slug);
  return pageMetadata({
    title: `${title}: the law in each state`,
    description: `${title}: find the main law on this topic in your state, read its own words and see where they came from. Free. Not legal advice.`,
    path: `/topics/${slug}`,
  });
}

const FEDERAL = "United States";

export default async function TopicPage({ params }: Props) {
  const { title, group, note, places } = await getTopic((await params).slug);
  const listed = new Set(places.map((p) => p.place));
  // A topic with only federal law, like bankruptcy, is not missing 50 states.
  const missing = [...listed].some((place) => place !== FEDERAL) ? STATES.filter((s) => !listed.has(s.name)) : [];
  const search = (jurisdiction?: string) => href("/search", { q: title, jurisdiction });

  return (
    <div className="wrap pt-6 sm:pt-8">
      <nav aria-label="Breadcrumb" className="text-[15px]">
        <Link href="/topics" className="link">
          Laws by topic
        </Link>{" "}
        <span aria-hidden="true">›</span> {group}
      </nav>
      <h1 className="title-page mt-6">{title}</h1>
      <p className="mt-3 max-w-[65ch] text-[18px] leading-[28px]">
        {places.length > 0
          ? "These are the main laws we found on this topic. Other laws may apply too."
          : "We don't hold a main law on this topic yet."}{" "}
        <Link href={search()} className="link">
          Search for more laws about this
        </Link>
        .
      </p>

      {note && <p className="mt-6 max-w-[70ch] bg-surface-2 p-4 text-[18px] leading-[28px] text-ink-900">{note}</p>}

      {places.length > 0 && (
        <ul className="mt-8 divide-y divide-border-subtle border-y border-border-subtle">
          {places.map(({ place, laws }) => (
            <li key={place} className="py-4 sm:grid sm:grid-cols-[minmax(0,1fr)_minmax(0,3fr)] sm:gap-x-6">
              <h2 className="text-[18px] font-semibold leading-[28px] text-ink-900">
                {place === FEDERAL ? "Federal law" : place}
              </h2>
              <ul className="space-y-2">
                {laws.map((law) => (
                  <li key={law.id}>
                    <Link href={`/statute/${law.id}`} className="link text-[17px]">
                      {law.heading ?? law.citation}
                    </Link>
                    {law.heading && <span className="block font-serif text-[16px]">{law.citation}</span>}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}

      {missing.length > 0 && (
        <section aria-labelledby="missing-heading" className="mt-10">
          <h2 id="missing-heading" className="title-section">
            Not listed
          </h2>
          <p className="mt-2 max-w-[65ch]">
            We have not picked out a main law for these places. They may still have one. Each link searches that
            place&apos;s law.
          </p>
          <ul className="mt-2 columns-2 gap-x-6 sm:columns-3 xl:columns-4">
            {missing.map((state) => (
              <li key={state.code} className="break-inside-avoid">
                <Link href={search(state.code.toLowerCase())} className="link flex min-h-10 items-center py-1">
                  {state.name}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
