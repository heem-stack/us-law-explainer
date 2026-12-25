import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { ExternalLink } from "@/components/ExternalLink";
import { apiClient } from "@/lib/api/client";
import type { CoverageItem } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { findState } from "@/lib/us-states";

export const metadata: Metadata = { title: "What we have | US Law Explainer" };

const LINK = "font-medium text-accent-600 underline underline-offset-2";
const BODIES = { constitution: "Constitution", statutes: "Laws passed by lawmakers", regulations: "Regulations" };
const STATUS = { complete: "All of it", partial: "Part of it", missing: "Not yet" };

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
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <h1 className="text-[32px] font-bold leading-[40px] text-ink-900">What we have, and what we don&apos;t</h1>
      {items.length > 0 ? (
        <>
          <p className="mt-2 max-w-2xl text-ink-700">
            We hold {sections.toLocaleString("en-US")} sections of law. This list has a line for each place&apos;s
            constitution, laws and regulations, including the ones we are missing. For
            county and city laws,{" "}
            <Link href="/local-law" className={LINK}>
              see where to look
            </Link>
            .
          </p>
          <ul className="mt-6 space-y-3">
            {federalFirst.map(([code, bodies]) => (
              <li key={code} className="rounded-md border border-border-subtle bg-surface-0 p-4">
                <h2 className="text-[20px] font-semibold leading-[28px] text-ink-900">{bodies[0].place}</h2>
                <dl className="mt-2 space-y-2 text-[14px]">
                  {bodies.map((item) => (
                    <div key={item.body} className="sm:flex sm:gap-3">
                      <dt className="font-medium text-ink-900 sm:w-52 sm:shrink-0">{BODIES[item.body]}</dt>
                      <dd className="text-ink-700">
                        <Holding item={item} />
                      </dd>
                    </div>
                  ))}
                </dl>
                {coveredCodes.has(code) && (
                  <p className="mt-3">
                    <Link href={`/search?jurisdiction=${code.toLowerCase()}`} className={LINK}>
                      Browse {code === "US" ? "federal" : bodies[0].place} law
                    </Link>
                    {bodies.every((b) => b.loadedSections === 0) && " (some of it, not counted in this list yet)"}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </>
      ) : (
        <>
          <p className="mt-2 max-w-2xl text-ink-700">
            We have not measured how much of each place&apos;s law we hold. We have at least some law from these places:
          </p>
          <ul className="mt-4 space-y-2">
            {covered.map((j) => (
              <li key={j.id}>
                <Link href={`/search?jurisdiction=${j.abbreviation!.toLowerCase()}`} className={LINK}>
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
  return (
    <>
      <strong className="text-ink-900">{STATUS[item.status]}</strong>
      {item.loadedSections > 0 && `, ${item.loadedSections.toLocaleString("en-US")} sections`}
      {item.asOf && `, as of ${formatDate(item.asOf)}`}. {item.knownGaps}{" "}
      {item.status !== "complete" && url && <ExternalLink href={url}>Read it on the official site</ExternalLink>}
    </>
  );
}
