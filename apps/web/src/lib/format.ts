import type { LawVersion } from "./api/types";

/** Dates arrive as plain days ("2003-06-26"). Formatting them in UTC keeps
 * the day from slipping back by one west of Greenwich. */
export function formatDate(isoDate: string): string {
  return new Intl.DateTimeFormat("en-US", { dateStyle: "long", timeZone: "UTC" }).format(new Date(isoDate));
}

/** What the start date of a text means, in words. */
export function describeStart(v: LawVersion): string {
  const date = formatDate(v.startDate);
  if (!v.startDateIsOfficial) return `Text as of ${date}`;
  return new Date(v.startDate) > new Date() ? `Takes effect ${date}` : `In effect since ${date}`;
}

/** The engine names a chapter by its whole trail, "Texas › Title 1 › Chapter 2". */
export const shortCitation = (citation: string) => citation.split(" › ").at(-1)!;

export const yearOf = (isoDate: string) => isoDate.slice(0, 4);

const ordinals = new Intl.PluralRules("en-US", { type: "ordinal" });
const SUFFIXES: Partial<Record<Intl.LDMLPluralRule, string>> = { one: "st", two: "nd", few: "rd" };

export const ordinal = (n: number) => `${n}${SUFFIXES[ordinals.select(n)] ?? "th"}`;
