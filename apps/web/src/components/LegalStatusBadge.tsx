import type { LegalStatus } from "@/lib/api/types";

const STATUS_LABELS: Record<LegalStatus["statuteStatus"], string> = {
  active: "Current and enforced",
  amended: "Current and enforced (amended)",
  repealed: "Repealed",
  superseded: "Superseded",
};

const IMPACT_LABELS: Record<NonNullable<LegalStatus["caseImpact"]>["impactType"], string> = {
  struck_down_whole: "struck down",
  struck_down_in_part: "struck down in part",
  upheld: "upheld",
  narrowed: "narrowed",
};

/**
 * The legal-status badge: a FACT, sourced to a named court holding.
 *
 * Hard rule from docs/mvp-tech-spec.md §9: this must be a visually and
 * structurally separate panel from the disparity panel (DisparityPanel.tsx)
 * — never merged into one score, badge, or sentence. Do not add disparity
 * data, editorial characterization, or anything not sourced to a court
 * holding into this component.
 */
export function LegalStatusBadge({ legalStatus }: { legalStatus: LegalStatus }) {
  const { statuteStatus, caseImpact } = legalStatus;

  if (statuteStatus === "repealed" || statuteStatus === "superseded") {
    return (
      <section
        aria-labelledby="legal-status-heading"
        className="rounded-lg border-2 border-slate-400 bg-slate-100 p-5"
      >
        <h2 id="legal-status-heading" className="text-sm font-semibold uppercase tracking-wide text-slate-600">
          Legal status
        </h2>
        <div className="mt-2 flex items-start gap-3">
          <span aria-hidden="true" className="text-2xl leading-none">
            🪦
          </span>
          <p className="text-lg font-bold text-slate-800">{STATUS_LABELS[statuteStatus]}</p>
        </div>
      </section>
    );
  }

  if (caseImpact && (caseImpact.impactType === "struck_down_whole" || caseImpact.impactType === "struck_down_in_part")) {
    const year = new Date(caseImpact.decisionDate).getFullYear();
    return (
      <section
        aria-labelledby="legal-status-heading"
        className="rounded-lg border-2 border-slate-400 bg-slate-100 p-5"
      >
        <h2 id="legal-status-heading" className="text-sm font-semibold uppercase tracking-wide text-slate-600">
          Legal status
        </h2>
        <div className="mt-2 flex items-start gap-3">
          <span aria-hidden="true" className="text-2xl leading-none">
            🪦
          </span>
          <div>
            <p className="text-lg font-bold text-slate-800">
              Zombie law — {IMPACT_LABELS[caseImpact.impactType]} by courts, but never erased from the books
            </p>
            <p className="mt-1 text-slate-700">
              {caseImpact.impactType === "struck_down_whole" ? "Struck down" : "Struck down in part"} by{" "}
              <cite className="italic">{caseImpact.caseName}</cite>, {caseImpact.caseCitation} ({caseImpact.court},{" "}
              {year}).
            </p>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby="legal-status-heading" className="rounded-lg border-2 border-green-700 bg-green-50 p-5">
      <h2 id="legal-status-heading" className="text-sm font-semibold uppercase tracking-wide text-green-800">
        Legal status
      </h2>
      <div className="mt-2 flex items-center gap-3">
        <span aria-hidden="true" className="text-2xl leading-none text-green-700">
          ✅
        </span>
        <p className="text-lg font-bold text-green-900">{STATUS_LABELS[statuteStatus]}</p>
      </div>
    </section>
  );
}
