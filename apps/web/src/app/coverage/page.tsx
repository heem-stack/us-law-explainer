import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { ExternalLink } from "@/components/ExternalLink";
import { EmptyCircleIcon, FullCircleIcon, HalfCircleIcon } from "@/components/icons";
import { apiClient } from "@/lib/api/client";
import type { CoverageItem } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { findState } from "@/lib/us-states";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "What laws we have, by state",
  description:
    "Which federal, state and D.C. constitutions, laws and regulations you can read on US Law Explainer, how complete each one is, and what is missing.",
  path: "/coverage",
});

const BODIES = [
  { body: "constitution", label: "Constitution" },
  { body: "statutes", label: "Laws passed by lawmakers" },
  { body: "regulations", label: "Regulations" },
] as const;
const STATUS = {
  complete: { label: "All of it", Icon: FullCircleIcon },
  partial: { label: "Part of it", Icon: HalfCircleIcon },
  missing: { label: "Not yet", Icon: EmptyCircleIcon },
};
const COLUMNS = "lg:grid lg:grid-cols-[1.1fr_1fr_1.3fr_1.3fr] lg:gap-x-8";

/** What this site holds of each place's law and, just as plainly, what it lacks. */
export default async function CoveragePage() {
  await connection();
  const [items, jurisdictions] = await Promise.all([apiClient.getCoverage(), apiClient.getJurisdictions()]);
  const covered = jurisdictions.filter((j) => j.hasLaws && j.abbreviation);
  const coveredCodes = new Set(covered.map((j) => j.abbreviation));
  const places = Map.groupBy(items, (i) => i.code);
  const federalFirst = [...places].sort(([a], [b]) => Number(b === "US") - Number(a === "US"));
  const sections = items.reduce((sum, i) => sum + i.loadedSections, 0);

  return (
    <div className="wrap pt-10 sm:pt-14">
      <h1 className="title-page">What we have, and what we don&apos;t</h1>
      {items.length > 0 ? (
        <>
          <p className="mt-3 max-w-[65ch] text-[18px] leading-[28px]">
            We hold {sections.toLocaleString("en-US")} sections of law. This list shows how much of each place&apos;s
            constitution, laws and regulations we have, and what is missing. For county and city laws,{" "}
            <Link href="/local-law" className="link">
              see where to look
            </Link>
            .
          </p>
          {/* Column names for wide screens. Each cell also carries its own, for everyone else. */}
          <div
            aria-hidden="true"
            className={`mt-10 hidden border-b-2 border-ink-900 pb-2 font-semibold text-ink-900 ${COLUMNS}`}
          >
            <span>Place</span>
            {BODIES.map(({ body, label }) => (
              <span key={body}>{label}</span>
            ))}
          </div>
          <ul className="mt-8 divide-y divide-border-subtle border-t border-border-subtle lg:mt-0 lg:border-t-0">
            {federalFirst.map(([code, bodies]) => (
              <li key={code} className={`py-5 ${COLUMNS}`}>
                <div>
                  <h2 className="text-[18px] font-semibold leading-[26px] text-ink-900">{bodies[0].place}</h2>
                  {coveredCodes.has(code) && (
                    <p className="mt-1 text-[15px]">
                      <Link href={`/search?jurisdiction=${code.toLowerCase()}`} className="link">
                        Browse {code === "US" ? "federal" : bodies[0].place} law
                      </Link>
                      {bodies.every((b) => b.loadedSections === 0) && " (some of it, not counted in this list yet)"}
                    </p>
                  )}
                </div>
                <dl className="mt-3 space-y-3 text-[15px] leading-[22px] sm:grid sm:grid-cols-3 sm:gap-x-6 sm:space-y-0 lg:contents">
                  {BODIES.map(({ body, label }) => {
                    const item = bodies.find((b) => b.body === body);
                    return (
                      <div key={body} className="grid grid-cols-[8.5rem_1fr] gap-x-3 sm:block">
                        <dt className="font-semibold text-ink-900 lg:sr-only">{label}</dt>
                        <dd>{item ? <Holding item={item} /> : "Not listed"}</dd>
                      </div>
                    );
                  })}
                </dl>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <>
          <p className="mt-3 max-w-[65ch] text-[18px] leading-[28px]">
            We have not measured how much of each place&apos;s law we hold. We have at least some law from these places:
          </p>
          <ul className="mt-4 columns-2 gap-x-6 sm:columns-3">
            {covered.map((j) => (
              <li key={j.id} className="break-inside-avoid py-2">
                <Link href={`/search?jurisdiction=${j.abbreviation!.toLowerCase()}`} className="link">
                  {j.name}
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function Holding({ item }: { item: CoverageItem }) {
  // Our own checked link opens a page to read. The list's may be a data file.
  const url =
    (item.body === "statutes" && findState(item.code)?.codeUrl) ||
    (item.officialUrl?.endsWith(".zip") ? null : item.officialUrl);
  const { label, Icon } = STATUS[item.status];
  return (
    <>
      <strong className="flex items-center gap-2 font-semibold text-ink-900">
        <Icon className="h-3.5 w-3.5 shrink-0" />
        {label}
      </strong>
      {item.loadedSections > 0 && (
        <p>
          {item.loadedSections.toLocaleString("en-US")} sections{item.asOf && `, as of ${formatDate(item.asOf)}`}
        </p>
      )}
      {item.knownGaps && <p>{item.knownGaps}</p>}
      {item.status !== "complete" && url && (
        <p>
          <ExternalLink href={url}>Read it on the official site</ExternalLink>
        </p>
      )}
    </>
  );
}
