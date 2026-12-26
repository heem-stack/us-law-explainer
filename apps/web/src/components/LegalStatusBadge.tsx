import type { CourtRuling, StatedDates, StatuteStatus } from "@/lib/api/types";
import { yearOf } from "@/lib/format";
import { outsideToday, RULING_LABELS, strikeDownIn, UNCHECKED } from "@/lib/legal-status";
import { CheckIcon, SlashIcon, TriangleWarningIcon } from "./icons";

const PILL =
  "inline-flex min-h-9 items-center gap-2 rounded-sm border px-3 py-1.5 text-[15px] font-semibold leading-[22px]";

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
  stated,
}: {
  status: StatuteStatus;
  rulings: CourtRuling[];
  droppedFromSource: boolean;
  stated: StatedDates;
}) {
  const strikeDown = strikeDownIn(rulings);
  if (strikeDown) {
    return (
      <span className={`${PILL} border-status-struck-border bg-status-struck-bg text-status-struck-text`}>
        <TriangleWarningIcon className="h-4 w-4 shrink-0" />
        <span>
          {RULING_LABELS[strikeDown.type]}, see{" "}
          <a href="#court-rulings-heading" className="underline underline-offset-[3px]">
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
        <SlashIcon className="h-4 w-4 shrink-0" />
        No longer in the latest copy of this code
      </span>
    );
  }
  if (status === "repealed" || status === "superseded") {
    return (
      <span className={`${PILL} border-status-repealed-border bg-status-repealed-bg text-status-repealed-text`}>
        <SlashIcon className="h-4 w-4 shrink-0" />
        {status === "repealed" ? "Repealed" : "Replaced"}
      </span>
    );
  }
  const outside = outsideToday(stated);
  if (outside) {
    return (
      <span className={`${PILL} border-status-repealed-border bg-status-repealed-bg text-status-repealed-text`}>
        <SlashIcon className="h-4 w-4 shrink-0" />
        {outside}
      </span>
    );
  }
  if (rulings.length === 0) {
    return <span className={`${PILL} border-border-strong bg-surface-0 text-ink-900`}>{UNCHECKED}</span>;
  }
  return (
    <span className={`${PILL} border-status-active-border bg-status-active-bg text-status-active-text`}>
      <CheckIcon className="h-4 w-4 shrink-0" />
      Active
    </span>
  );
}
