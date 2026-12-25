import type { DisparityFinding } from "@/lib/api/types";
import { ExternalLink } from "./ExternalLink";

/**
 * Panel C — Documented Enforcement Disparities. Curated, cited
 * STATISTICAL/EDITORIAL characterization — never the platform's own
 * first-person claim, never AI-generated (docs/mvp-tech-spec.md §6.3).
 *
 * Hard rules (docs/design-system.md §2.3, §2.4, §5.2, §6.4):
 * - Neutral ink-700 text only — never a status color, never a score or
 *   gauge. This panel must never visually echo LegalStatusBadge.tsx.
 * - Every finding renders its source, year, and population studied
 *   inline, in the same entry as the finding — never a tooltip/footnote.
 * - This panel gets its own surface-1 tint and sits ≥32px below
 *   Panel A/B, enforced by the parent page layout, not here.
 */
export function DisparityPanel({ findings }: { findings: DisparityFinding[] }) {
  return (
    <section aria-labelledby="disparity-heading" className="bg-surface-1 p-5 sm:p-8">
      <h2 id="disparity-heading" className="title-section">
        Documented enforcement disparities
      </h2>

      {findings.length === 0 ? (
        <p className="mt-3 max-w-[62ch]">
          We have no published findings about this law yet. When we do, each one will name its source, its year and
          the people it studied.
        </p>
      ) : (
        <>
          <p className="mt-3 max-w-[62ch]">
            Each finding below is the work of the source it names. It describes the group studied, not why a difference
            exists.
          </p>
          <ul className="mt-4 max-w-[62ch] divide-y divide-border-strong border-t border-border-strong">
            {findings.map((finding) => (
              <li key={finding.id} className="py-5">
                <p className="text-[17px] leading-[27px]">{finding.findingText}</p>
                <p className="mt-2 text-[15px] leading-[22px]">
                  <ExternalLink href={finding.sourceUrl}>{finding.sourceName}</ExternalLink>
                  {`, ${finding.sourceYear} · Population studied: ${finding.populationStudied}`}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
