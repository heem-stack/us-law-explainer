import { SITE_URL } from "./site";

const escape = (text: string) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;");

/** A sitemap, or an index of sitemaps, from addresses on this site. */
export function sitemapResponse(kind: "urlset" | "sitemapindex", paths: string[]): Response {
  const entry = kind === "urlset" ? "url" : "sitemap";
  const body = paths.map((path) => `<${entry}><loc>${escape(SITE_URL + path)}</loc></${entry}>`).join("\n");
  return new Response(
    `<?xml version="1.0" encoding="UTF-8"?>\n<${kind} xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${body}\n</${kind}>\n`,
    { headers: { "content-type": "application/xml; charset=utf-8", "cache-control": "public, max-age=86400" } },
  );
}
