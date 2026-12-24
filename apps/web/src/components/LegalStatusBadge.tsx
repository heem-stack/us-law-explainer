import type { LegalStatus } from "@/lib/api/types";
import { CheckIcon, SlashIcon, TriangleWarningIcon } from "./icons";

const IMPACT_LABELS: Record<NonNullable<LegalStatus["caseImpact"]>["impactType"], string> = {
  struck_down_whole: "struck down",
  struck_down_in_part: "struck down in part",
  upheld: "upheld",
  narrowed: "narrowed",
};

/**
 * The legal-status badge: a pill (icon + text in one bordered container,
 * per docs/design-system.md §6.2) carrying a FACT sourced to a named court
 * holding. Status is never color-only — icon and text word both carry it.
 *
 * Hard rule (design-system.md §2.3, §5.2): this never lives inside the
 * disparity panel, never shares a color with a disparity finding, and is
 * never merged into one score with DisparityPanel.tsx.
 */
export function LegalStatusBadge({ legalStatus }: { legalStatus: LegalStatus }) {
  const { statuteStatus, caseImpact } = legalStatus;
  const isStruckDown =
    caseImpact?.impactType === "struck_down_whole" || caseImpact?.impactType === "struck_down_in_part";

  if (isStruckDown && caseImpact) {
    const year = new Date(caseImpact.decisionDate).getFullYear();
    return (
      <span className="inline-flex h-7 items-center gap-1.5 rounded-md border border-status-struck-border bg-status-struck-bg px-2.5 text-[12px] font-semibold uppercase tracking-wide text-status-struck-text">
        <TriangleWarningIcon className="h-3.5 w-3.5 shrink-0" />
        {IMPACT_LABELS[caseImpact.impactType]} — see{" "}
        <a
          href={`https://www.courtlistener.com/?q=${encodeURIComponent(caseImpact.caseCitation)}`}
          target="_blank"
          rel="noopener noreferrer"
          className="normal-case underline underline-offset-2"
        >
          {caseImpact.caseName} ({year})
        </a>
      </span>
    );
  }

  if (statuteStatus === "repealed" || statuteStatus === "superseded") {
    return (
      <span className="inline-flex h-7 items-center gap-1.5 rounded-md border border-status-repealed-border bg-status-repealed-bg px-2.5 text-[12px] font-semibold uppercase tracking-wide text-status-repealed-text">
        <SlashIcon className="h-3.5 w-3.5 shrink-0" />
        {statuteStatus === "repealed" ? "Repealed" : "Superseded"}
      </span>
    );
  }

  return (
    <span className="inline-flex h-7 items-center gap-1.5 rounded-md border border-status-active-border bg-status-active-bg px-2.5 text-[12px] font-semibold uppercase tracking-wide text-status-active-text">
      <CheckIcon className="h-3.5 w-3.5 shrink-0" />
      Active
    </span>
  );
}

/** A short, non-pill summary used in search-result list items. */
export function legalStatusListLabel(legalStatus: LegalStatus): string {
  const isStruckDown =
    legalStatus.caseImpact?.impactType === "struck_down_whole" ||
    legalStatus.caseImpact?.impactType === "struck_down_in_part";
  if (isStruckDown) return "Struck down by a court";
  if (legalStatus.statuteStatus === "repealed") return "Repealed";
  if (legalStatus.statuteStatus === "superseded") return "Superseded";
  return "Active";
}
