import Form from "next/form";
import Link from "next/link";
import { TopicSuggestions } from "./TopicSuggestions";
import { SearchIcon } from "./icons";

/** A plain GET form, so it works before the page's scripts have loaded. */
export function SearchBar({
  query = "",
  within,
  onNavy = false,
}: {
  query?: string;
  /** Keep the search inside this place, e.g. { code: "tx", name: "Texas" }. */
  within?: { code: string; name: string };
  onNavy?: boolean;
}) {
  return (
    <Form action="/search" role="search" aria-label="Search laws">
      <label
        htmlFor="search-input"
        className={`mb-2 block text-[16px] font-semibold ${onNavy ? "text-white" : "text-ink-900"}`}
      >
        {within ? `Search ${within.name} law` : "Search federal and state law"}
      </label>
      <div className="flex flex-col gap-2 sm:flex-row sm:gap-0">
        <div className="relative flex-1">
          <SearchIcon className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-500" />
          <input
            key={query}
            id="search-input"
            type="search"
            name="q"
            defaultValue={query}
            required
            maxLength={300}
            list="search-topics"
            aria-describedby="search-hint"
            className={`h-12 w-full rounded-sm border bg-surface-0 pl-11 pr-4 text-[17px] text-ink-900 focus-visible:relative focus-visible:z-10 sm:rounded-r-none ${
              onNavy ? "border-surface-0" : "border-border-strong sm:border-r-0"
            }`}
          />
          <TopicSuggestions id="search-topics" inputId="search-input" />
        </div>
        {within && <input type="hidden" name="jurisdiction" value={within.code} />}
        <button
          type="submit"
          className={`btn-primary min-h-12 px-7 sm:rounded-l-none ${onNavy ? "border border-on-navy" : ""}`}
        >
          Search
        </button>
      </div>
      <p id="search-hint" className={`mt-2 text-[15px] ${onNavy ? "text-on-navy" : "text-ink-500"}`}>
        Use everyday words, like &ldquo;can police search my car,&rdquo; or a citation, like 18 U.S.C. § 1001.
      </p>
      <p className={`mt-1 text-[15px] ${onNavy ? "text-on-navy" : "text-ink-500"}`}>
        This is information, not legal advice. Leave out names and private details. By searching, you agree to our{" "}
        <Link href="/terms" className={onNavy ? "font-medium text-white underline underline-offset-[3px]" : "link"}>
          terms of use
        </Link>
        .
      </p>
    </Form>
  );
}
