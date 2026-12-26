import Link from "next/link";
import type { LawLink, SearchHit } from "@/lib/api/types";
import { shortCitation } from "@/lib/format";
import { statusLabel } from "@/lib/legal-status";
import { Credit } from "./Credit";
import { LinkPending } from "./LinkPending";

/** The whole row is the link, so it is easy to hit on a phone. */
const ROW = "group block py-4 hover:bg-surface-1 sm:-mx-3 sm:px-3";
const TITLE = "link group-hover:decoration-current";

/** Laws, titles or chapters to open. Every row is a link to its own page. */
export function LawList({ laws }: { laws: LawLink[] }) {
  return (
    <ul className="mt-5 divide-y divide-border-subtle border-y border-border-subtle">
      {laws.map((law) => (
        <li key={law.id}>
          <Link
            href={`/statute/${law.id}`}
            className={`${ROW} sm:grid sm:grid-cols-[minmax(0,1fr)_minmax(0,3fr)] sm:items-baseline sm:gap-x-6 sm:py-3`}
          >
            <span className={`block break-words font-serif text-[16px] ${law.heading ? "text-ink-700" : TITLE}`}>
              {shortCitation(law.citation)}
              {!law.heading && <LinkPending />}
            </span>
            {law.heading && (
              <span>
                <span className={`${TITLE} text-[17px]`}>{law.heading}</span>
                <LinkPending />
              </span>
            )}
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
      <ul className="mt-6 max-w-4xl divide-y divide-border-subtle border-y border-border-subtle">
        {hits.map((hit) => (
          <li key={hit.id}>
            <Link href={`/statute/${hit.id}`} className={`${ROW} py-5`}>
              <h2 className={`${TITLE} text-[20px] font-semibold leading-[28px]`}>{hit.heading ?? hit.citation}</h2>
              <LinkPending />
              <span className="mt-1 block text-[15px] text-ink-500">
                <span className="font-serif text-[16px] text-ink-900">{hit.citation}</span> · {hit.jurisdictionName} ·{" "}
                {statusLabel(hit.status, hit.rulings, hit)}
              </span>
              <p className="mt-2 line-clamp-3 max-w-[62ch]">{hit.excerpt}</p>
            </Link>
          </li>
        ))}
      </ul>
      {credits.length > 0 && (
        <div className="mt-6 max-w-[80ch] break-words text-[14px] text-ink-500">
          <h2 className="font-semibold">Credit for the texts above</h2>
          <ul>
            {credits.map((credit) => (
              <li key={credit}>
                <Credit text={credit} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
