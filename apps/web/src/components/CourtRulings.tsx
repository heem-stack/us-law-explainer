import type { CourtRuling } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { RULING_LABELS } from "@/lib/legal-status";
import { ExternalLink } from "./ExternalLink";

/** Every verified ruling, not only the one the badge names. */
export function CourtRulings({ rulings }: { rulings: CourtRuling[] }) {
  return (
    <section
      aria-labelledby="court-rulings-heading"
      className="rounded-md border border-border-subtle bg-surface-0 p-6"
    >
      <h2 id="court-rulings-heading" className="text-[24px] font-bold leading-[32px] text-ink-900">
        Court Rulings
      </h2>
      {rulings.length === 0 ? (
        <p className="mt-3 text-ink-700">
          We have not recorded a court ruling on this law. That does not mean there isn&apos;t one.
        </p>
      ) : (
        <ul className="mt-3 space-y-4">
          {rulings.map((r) => (
            <li key={r.id} className="text-ink-700">
              <strong className="text-ink-900">{RULING_LABELS[r.type]}</strong> in{" "}
              <ExternalLink href={`https://www.courtlistener.com/?q=${encodeURIComponent(`"${r.caseCitation}"`)}`}>
                {r.caseName}, {r.caseCitation}
              </ExternalLink>
              . {r.court}, {formatDate(r.decisionDate)}.
              {!r.aboutCurrentText && (
                <> This ruling was about a different version of this law. The words may have changed since then.</>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
