import type { CourtRuling, RulingType, StatuteStatus } from "./api/types";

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

/** The status in words, for lists. */
export function statusLabel(status: StatuteStatus, rulings: CourtRuling[]): string {
  const strikeDown = strikeDownIn(rulings);
  if (strikeDown) return `${RULING_LABELS[strikeDown.type]} by a court`;
  if (status === "repealed") return "Repealed";
  if (status === "superseded") return "Replaced by a newer version";
  return rulings.length > 0 ? "Active" : UNCHECKED;
}
