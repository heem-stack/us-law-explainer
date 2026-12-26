import type { Metadata } from "next";
import type { Law } from "./api/types";
import { shortCitation } from "./format";
import { statusLabel, UNCHECKED } from "./legal-status";
import { OWNER, SITE_NAME, SITE_URL } from "./site";

/** What search engines and link previews show for a page. */
export function pageMetadata({
  title,
  description,
  path,
  index = true,
}: {
  title: string;
  description: string;
  /** The page's one address: every other way to reach it names this one. */
  path: string;
  /** False keeps the page out of search engines. They still follow its links. */
  index?: boolean;
}): Metadata {
  return {
    title,
    description,
    // Naming an address and asking not to be listed are mixed signals: do one.
    ...(index ? { alternates: { canonical: path } } : { robots: { index: false, follow: true } }),
    openGraph: { title, description, url: path, siteName: SITE_NAME, type: "website", locale: "en_US", images: [PREVIEW] },
    twitter: { card: "summary_large_image" },
  };
}

const PREVIEW = { url: "/preview.png", width: 1200, height: 630, alt: "US Law Explainer: find a law and read what it says" };

/** Cuts at a word, so a long text fits a search result. */
export function clip(text: string, max: number): string {
  const line = text.replace(/\s+/g, " ").trim();
  if (line.length <= max) return line;
  const cut = line.slice(0, max);
  return `${cut.slice(0, Math.max(cut.lastIndexOf(" "), max - 30)).replace(/[\s,;:.(—-]+$/, "")}…`;
}

/** "Tex. Penal Code § 21.06: Homosexual conduct", or "Ohio, Title 55, Chapter 5511: State Highway System". */
export function lawTitle(law: Pick<Law, "citation" | "heading">): string {
  const trail = law.citation.split(" › ");
  const last = trail.at(-1)!;
  // "Constitution of Texas" already says where it is from.
  const name = trail.length === 2 && last.includes(trail[0]) ? last : trail.join(", ");
  // Federal regulations repeat the part number: "PART 1—DEFINITIONS".
  const heading = law.heading?.trim().replace(/\.$/, "").replace(/^part \S+?—/i, "");
  return heading && heading !== last ? `${name}: ${clip(heading, 100)}` : name;
}

export function lawDescription(law: Law): string {
  const { version, summary, jurisdiction } = law;
  if (!version) {
    return clip(`Browse ${lawTitle(law)}. Open each part to read the law's own words and see where they came from.`, 200);
  }
  // A result must not pass off a dead law as a live one.
  const status = statusLabel(version.status, law.rulings, version);
  const warning = status === UNCHECKED || status === "Active" ? "" : `${status}. `;
  return clip(`${warning}${summary?.text ?? `${law.citation} (${jurisdiction.name}) says: ${version.text}`}`, 200);
}

const OWNER_ID = `${SITE_URL}/#owner`;

/** Who runs the site, and its name. Only what the pages themselves say. */
export const siteJsonLd = {
  "@context": "https://schema.org",
  "@graph": [
    { "@type": "Organization", "@id": OWNER_ID, name: OWNER },
    {
      "@type": "WebSite",
      "@id": `${SITE_URL}/#website`,
      name: SITE_NAME,
      url: `${SITE_URL}/`,
      inLanguage: "en-US",
      publisher: { "@id": OWNER_ID },
    },
  ],
};

const lawUrl = (id: string) => `${SITE_URL}/statute/${id}`;

/** The breadcrumb shown on the page and, for a law with text, the law itself.
 * No claim about legal force: we rarely know what the courts have done. */
export function lawJsonLd(law: Law) {
  const { jurisdiction, ancestors } = law;
  const trail = [
    {
      name: jurisdiction.name,
      item: jurisdiction.abbreviation && `${SITE_URL}/search?jurisdiction=${jurisdiction.abbreviation.toLowerCase()}`,
    },
    ...ancestors.map((a) => ({
      name: shortCitation(a.citation) + (a.heading && a.heading !== shortCitation(a.citation) ? `: ${a.heading}` : ""),
      item: lawUrl(a.id),
    })),
    { name: shortCitation(law.citation), item: lawUrl(law.id) },
  ].filter((step) => step.item);
  const parent = ancestors.at(-1);
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "BreadcrumbList",
        itemListElement: trail.map((step, i) => ({ "@type": "ListItem", position: i + 1, ...step })),
      },
      ...(law.version
        ? [
            {
              "@type": "Legislation",
              "@id": lawUrl(law.id),
              url: lawUrl(law.id),
              name: law.heading ?? law.citation,
              legislationIdentifier: law.citation,
              legislationJurisdiction: { "@type": "AdministrativeArea", name: jurisdiction.name },
              inLanguage: "en-US",
              ...(law.sourceUrl && { isBasedOn: law.sourceUrl }),
              ...(parent && { isPartOf: lawUrl(parent.id) }),
            },
          ]
        : []),
    ],
  };
}
