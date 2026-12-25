"use client";

import { useState } from "react";
import { ChevronDownIcon } from "./icons";

/**
 * Panel B: the law's own words, in the serif type. On a phone a long text
 * that sits below a summary starts folded (docs/design-system.md §5.3), with
 * its first lines showing.
 */
export function StatuteTextPanel({ text, startFolded }: { text: string; startFolded: boolean }) {
  const [folded, setFolded] = useState(startFolded);
  return (
    <section
      aria-labelledby="statute-text-heading"
      className="rounded-md border border-border-subtle bg-surface-1 p-6"
    >
      <h2 id="statute-text-heading" className="text-[24px] font-bold leading-[32px] text-ink-900">
        Statute Text
      </h2>
      <p
        id="statute-text"
        className={`mt-3 max-w-[68ch] whitespace-pre-line break-words font-serif text-[17px] leading-[27px] text-ink-700 ${
          folded ? "max-lg:line-clamp-4" : ""
        }`}
      >
        {text}
      </p>
      {startFolded && (
        <button
          type="button"
          aria-expanded={!folded}
          aria-controls="statute-text"
          onClick={() => setFolded(!folded)}
          className="mt-3 inline-flex items-center gap-1 text-[14px] font-medium text-accent-600 underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600 lg:hidden"
        >
          {folded ? "View full statute text" : "Show less"}
          <ChevronDownIcon className={`h-4 w-4 shrink-0 ${folded ? "" : "rotate-180"}`} />
        </button>
      )}
    </section>
  );
}
