import Link from "next/link";
import type { LawLink, SearchHit } from "@/lib/api/types";
import { shortCitation } from "@/lib/format";
import { statusLabel } from "@/lib/legal-status";

const CARD =
  "group block rounded-md border border-border-subtle bg-surface-0 p-4 shadow-[0_4px_12px_rgba(20,33,61,0.06)] hover:border-border-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600";
const TITLE = "mt-1 block font-semibold text-accent-600 group-hover:underline";

/** Laws, titles or chapters to open. Every row is a link to its own page. */
export function LawList({ laws }: { laws: LawLink[] }) {
  return (
    <ul className="mt-4 space-y-2">
      {laws.map((law) => (
        <li key={law.id}>
          <Link href={`/statute/${law.id}`} className={CARD}>
            <span className="block font-serif text-[14px] font-medium text-ink-500">{shortCitation(law.citation)}</span>
            {law.heading && <span className={`${TITLE} text-[16px]`}>{law.heading}</span>}
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function SearchHitList({ hits }: { hits: SearchHit[] }) {
  const credits = [...new Set(hits.flatMap((hit) => hit.attribution ?? []))];
  return (
    <>
      <ul className="mt-4 space-y-4">
        {hits.map((hit) => (
          <li key={hit.id}>
            <Link href={`/statute/${hit.id}`} className={CARD}>
              <span className="block text-[13px] font-medium leading-[18px] text-ink-500">
                <span className="font-serif text-[14px]">{hit.citation}</span> · {hit.jurisdictionName} ·{" "}
                {statusLabel(hit.status, hit.rulings)}
              </span>
              <h2 className={`${TITLE} text-[20px] leading-[28px]`}>{hit.heading ?? hit.citation}</h2>
              <p className="mt-2 line-clamp-3 text-ink-700">{hit.excerpt}</p>
            </Link>
          </li>
        ))}
      </ul>
      {credits.length > 0 && (
        <div className="mt-6 break-words text-[13px] text-ink-500">
          <h2 className="font-semibold">Credit for the texts above</h2>
          <ul>
            {credits.map((credit) => (
              <li key={credit}>{credit}</li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
