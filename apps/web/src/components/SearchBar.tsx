"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { SearchIcon } from "./icons";

export function SearchBar({ initialQuery = "" }: { initialQuery?: string }) {
  const router = useRouter();
  const [query, setQuery] = useState(initialQuery);
  const inputId = useId();

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    router.push(trimmed ? `/search?q=${encodeURIComponent(trimmed)}` : "/search");
  }

  return (
    <form onSubmit={handleSubmit} role="search" aria-label="Search federal and state law">
      <label htmlFor={inputId} className="mb-2 block text-[16px] font-semibold text-ink-900">
        Search
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-400" />
          <input
            id={inputId}
            type="search"
            name="q"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a question, or search a citation (e.g., 18 U.S.C. § 1001)"
            className="h-11 w-full rounded-md border border-border-strong bg-surface-0 pl-10 pr-4 text-[16px] text-ink-900 placeholder:text-ink-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
          />
        </div>
        <button
          type="submit"
          className="h-11 shrink-0 rounded-md bg-accent-600 px-6 text-[16px] font-semibold text-white hover:bg-accent-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-700"
        >
          Search
        </button>
      </div>
    </form>
  );
}
