import { apiClient } from "@/lib/api/client";
import { TOPICS } from "@/lib/api/types";
import { sitemapResponse } from "@/lib/sitemap";

export const dynamic = "force-dynamic";

const PAGES = ["/", "/topics", "/coverage", "/local-law", "/credits", "/contact", "/terms", "/privacy", "/accessibility"];
const MAX_LISTS = 20;

/**
 * Each place's titles and codes, not its two million sections: those are found
 * by following links. Listing them all would invite crawlers to keep the
 * database awake around the clock (README, "Search engines").
 */
export async function GET(_request: Request, { params }: { params: Promise<{ name: string }> }) {
  const code = (await params).name.replace(/\.xml$/, "");
  if (code === "pages") {
    const topics = (await apiClient.getTopics()).flatMap((group) => group.topics);
    return sitemapResponse("urlset", [
      ...PAGES,
      ...TOPICS.map((t) => `/search?topic=${t}`),
      ...topics.map((t) => `/topics/${t.slug}`),
    ]);
  }

  const place = (await apiClient.getJurisdictions()).find((j) => j.hasLaws && j.abbreviation?.toLowerCase() === code);
  if (!place) return new Response("Not found", { status: 404 });
  const paths = [`/search?jurisdiction=${code}`];
  for (let page = 1; page <= MAX_LISTS; page++) {
    const { items, hasMore } = await apiClient.listCode(place.id, null, page);
    paths.push(...items.map((law) => `/statute/${law.id}`));
    if (!hasMore) break;
  }
  return sitemapResponse("urlset", paths);
}
