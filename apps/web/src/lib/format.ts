/** Dates arrive as plain days ("2003-06-26"). Formatting them in UTC keeps
 * the day from slipping back by one west of Greenwich. */
export function formatDate(isoDate: string): string {
  return new Intl.DateTimeFormat("en-US", { dateStyle: "long", timeZone: "UTC" }).format(new Date(isoDate));
}

export const yearOf = (isoDate: string) => isoDate.slice(0, 4);

const ordinals = new Intl.PluralRules("en-US", { type: "ordinal" });
const SUFFIXES: Partial<Record<Intl.LDMLPluralRule, string>> = { one: "st", two: "nd", few: "rd" };

export const ordinal = (n: number) => `${n}${SUFFIXES[ordinals.select(n)] ?? "th"}`;
