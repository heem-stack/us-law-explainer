import type { CourtRuling, RulingType, StatedDates, StatuteStatus } from "./api/types";
import { formatDate } from "./format";

/** Most serious for the reader first. */
const SEVERITY: RulingType[] = ["struck_down_whole", "struck_down_in_part", "narrowed", "upheld"];

export const RULING_LABELS: Record<RulingType, string> = {
  struck_down_whole: "Struck down",
  struck_down_in_part: "Struck down in part",
  narrowed: "Narrowed",
  upheld: "Upheld",
};

/** The gravest strike-down, if any. A later "upheld" on one part of a law
 * must not hide that another court struck it down. */
export function strikeDownIn(rulings: CourtRuling[]): CourtRuling | undefined {
  return rulings
    .filter((r) => r.type === "struck_down_whole" || r.type === "struck_down_in_part")
    .sort((a, b) => SEVERITY.indexOf(a.type) - SEVERITY.indexOf(b.type))[0];
}

/** We hold no ruling on the law, which says nothing about what courts have done. "Active" would claim it is good law. */
export const UNCHECKED = "On the books, court rulings not checked";

/** Set when the law's own words put it outside today: it starts later, or it has ended. */
export function outsideToday({ statedStart, statedEnd }: StatedDates): string | null {
  const today = new Date().toISOString().slice(0, 10);
  if (statedStart && statedStart > today) return `Not in effect until ${formatDate(statedStart)}`;
  if (statedEnd && statedEnd <= today) return `Ended ${formatDate(statedEnd)}, by its own words`;
  return null;
}

/** The status in words, for lists. */
export function statusLabel(status: StatuteStatus, rulings: CourtRuling[], stated: StatedDates): string {
  const strikeDown = strikeDownIn(rulings);
  if (strikeDown) return `${RULING_LABELS[strikeDown.type]} by a court`;
  if (status === "repealed") return "Repealed";
  if (status === "superseded") return "Replaced by a newer version";
  const outside = outsideToday(stated);
  if (outside) return outside;
  return rulings.length > 0 ? "Active" : UNCHECKED;
}
