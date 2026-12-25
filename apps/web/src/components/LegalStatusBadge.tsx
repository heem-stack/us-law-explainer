import type { CourtRuling, StatuteStatus } from "@/lib/api/types";
import { yearOf } from "@/lib/format";
import { RULING_LABELS, strikeDownIn } from "@/lib/legal-status";
import { CheckIcon, SlashIcon, TriangleWarningIcon } from "./icons";

const PILL =
  "inline-flex min-h-7 items-center gap-1.5 rounded-md border px-2.5 py-1 text-[12px] font-semibold uppercase tracking-wide";

/**
 * A fact from the statute book or a named court ruling, in words and an icon
 * as well as color.
 *
 * Hard rule (docs/design-system.md §2.3, §5.2): never inside the disparity
 * panel, never sharing its colors, never merged with it into one score.
 */
export function LegalStatusBadge({
  status,
  rulings,
  droppedFromSource,
}: {
  status: StatuteStatus;
  rulings: CourtRuling[];
  droppedFromSource: boolean;
}) {
  const strikeDown = strikeDownIn(rulings);
  if (strikeDown) {
    return (
      <span className={`${PILL} border-status-struck-border bg-status-struck-bg text-status-struck-text`}>
        <TriangleWarningIcon className="h-3.5 w-3.5 shrink-0" />
        <span>
          {RULING_LABELS[strikeDown.type]} — see{" "}
          <a href="#court-rulings-heading" className="normal-case underline underline-offset-2">
            {strikeDown.caseName} ({yearOf(strikeDown.decisionDate)})
          </a>
        </span>
      </span>
    );
  }
  if (droppedFromSource) {
    // It may have been repealed, moved or renumbered. We don't know which.
    return (
      <span className={`${PILL} border-status-repealed-border bg-status-repealed-bg text-status-repealed-text`}>
        <SlashIcon className="h-3.5 w-3.5 shrink-0" />
        No longer in the latest copy of this code
      </span>
    );
  }
  if (status === "repealed" || status === "superseded") {
    return (
      <span className={`${PILL} border-status-repealed-border bg-status-repealed-bg text-status-repealed-text`}>
        <SlashIcon className="h-3.5 w-3.5 shrink-0" />
        {status === "repealed" ? "Repealed" : "Replaced"}
      </span>
    );
  }
  return (
    <span className={`${PILL} border-status-active-border bg-status-active-bg text-status-active-text`}>
      <CheckIcon className="h-3.5 w-3.5 shrink-0" />
      Active
    </span>
  );
}
