export type SearchParams = Promise<Record<string, string | string[] | undefined>>;

/** The first value of a query parameter, trimmed; "" when absent. */
export function param(value: string | string[] | undefined): string {
  return ((Array.isArray(value) ? value[0] : value) ?? "").trim();
}

/** A page number from the address: anything that isn't one is page 1. */
export function pageParam(value: string | string[] | undefined): number {
  const n = Number(param(value));
  return Number.isInteger(n) && n > 0 ? n : 1;
}

/** An address with only the parameters that have a value. */
export function href(path: string, params: Record<string, string | number | undefined>): string {
  const set = Object.entries(params).filter(([, v]) => v !== undefined && v !== "");
  const query = new URLSearchParams(set.map(([k, v]) => [k, String(v)])).toString();
  return query ? `${path}?${query}` : path;
}
