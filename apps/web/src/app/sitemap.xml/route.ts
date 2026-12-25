import { apiClient } from "@/lib/api/client";
import { sitemapResponse } from "@/lib/sitemap";

export const dynamic = "force-dynamic";

/** One sitemap for the site's own pages, then one for each place we have law from. */
export async function GET() {
  const places = (await apiClient.getJurisdictions()).filter((j) => j.hasLaws && j.abbreviation);
  return sitemapResponse("sitemapindex", [
    "/sitemaps/pages.xml",
    ...places.map((j) => `/sitemaps/${j.abbreviation!.toLowerCase()}.xml`),
  ]);
}
