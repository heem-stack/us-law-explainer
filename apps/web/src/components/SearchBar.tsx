import Form from "next/form";
import { SearchIcon } from "./icons";

/** A plain GET form, so it works before the page's scripts have loaded. */
export function SearchBar({
  query = "",
  within,
}: {
  query?: string;
  /** Keep the search inside this place, e.g. { code: "tx", name: "Texas" }. */
  within?: { code: string; name: string };
}) {
  return (
    <Form action="/search" role="search" aria-label="Search laws">
      <label htmlFor="search-input" className="mb-2 block text-[16px] font-semibold text-ink-900">
        {within ? `Search ${within.name} law` : "Search"}
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-400" />
          <input
            key={query}
            id="search-input"
            type="search"
            name="q"
            defaultValue={query}
            required
            maxLength={300}
            placeholder="Ask a question, or search a citation (e.g., 18 U.S.C. § 1001)"
            className="h-11 w-full rounded-md border border-border-strong bg-surface-0 pl-10 pr-4 text-[16px] text-ink-900 placeholder:text-ink-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
          />
        </div>
        {within && <input type="hidden" name="jurisdiction" value={within.code} />}
        <button
          type="submit"
          className="h-11 shrink-0 rounded-md bg-accent-600 px-6 text-[16px] font-semibold text-white hover:bg-accent-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-700"
        >
          Search
        </button>
      </div>
    </Form>
  );
}
