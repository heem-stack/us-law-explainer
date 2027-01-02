import type { CourtRuling } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { RULING_LABELS } from "@/lib/legal-status";
import { ExternalLink } from "./ExternalLink";

/** Every verified ruling, not only the one the badge names. */
export function CourtRulings({ rulings }: { rulings: CourtRuling[] }) {
  return (
    <section aria-labelledby="court-rulings-heading" className="py-8">
      <h2 id="court-rulings-heading" className="title-section scroll-mt-6">
        Court rulings
      </h2>
      {rulings.length === 0 ? (
        <p className="mt-3 max-w-[62ch]">
          We have not checked whether a court has ruled on this law. A court may have struck it down or limited it.
        </p>
      ) : (
        <ul className="mt-3 max-w-[62ch] space-y-4 text-[17px] leading-[27px]">
          {rulings.map((r) => (
            <li key={r.id}>
              <strong className="text-ink-900">{RULING_LABELS[r.type]}</strong> in{" "}
              <ExternalLink href={`https://www.courtlistener.com/?q=${encodeURIComponent(`"${r.caseCitation}"`)}`}>
                {r.caseName}, {r.caseCitation}
              </ExternalLink>
              . {r.court}, {formatDate(r.decisionDate)}.
              {!r.aboutCurrentText && (
                <> This ruling was about a different version of this law. The words may have changed since then.</>
              )}
              {r.explanation && <p className="mt-1">{r.explanation}</p>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
