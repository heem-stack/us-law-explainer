import type { Metadata } from "next";
import { JsonLd } from "@/components/JsonLd";
import { JurisdictionPicker } from "@/components/JurisdictionPicker";
import { SearchBar } from "@/components/SearchBar";
import { TopicList } from "@/components/TopicList";
import { pageMetadata, siteJsonLd } from "@/lib/seo";
import { SITE_NAME } from "@/lib/site";

const TITLE = `${SITE_NAME}: look up federal and state laws`;

export const metadata: Metadata = {
  ...pageMetadata({
    title: TITLE,
    description:
      "Look up U.S. federal and state law by question or citation. Read the law's own words and see where they came from. Free. General information, not legal advice.",
    path: "/",
  }),
  title: { absolute: TITLE },
  // Proves to Google Search Console and Bing Webmaster Tools that we own the site.
  // Removing a tag ends our access there.
  verification: {
    google: "nQ_tyWzRY9N_IpF7hjfBsP00V8j4PdlO0hjSxviMBqc",
    other: { "msvalidate.01": "A6C994E1D4A03DA08941082F59D89C1D" },
  },
};

export default function HomePage() {
  return (
    <>
      <JsonLd data={siteJsonLd} />
      <section aria-labelledby="hero-heading" className="on-navy border-t border-white/15 bg-ink-900">
        <div className="wrap pb-12 pt-10 sm:pb-16 sm:pt-14">
          <h1
            id="hero-heading"
            className="text-[32px] font-bold leading-[38px] tracking-[-0.015em] text-white sm:text-[44px] sm:leading-[52px]"
          >
            Find a law and read what it says
          </h1>
          <p className="mt-4 max-w-[60ch] text-[18px] leading-[28px] text-on-navy">
            Read the law&apos;s own words and see where they came from. Some laws also have a summary in plain English
            or a note about a court ruling.
          </p>
          <div className="mt-8 max-w-3xl">
            <SearchBar onNavy />
          </div>
        </div>
      </section>
      <div className="wrap divide-y divide-border-subtle">
        <TopicList />
        <JurisdictionPicker />
      </div>
    </>
  );
}
