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
    <section aria-labelledby="statute-text-heading" className="py-8">
      <h2 id="statute-text-heading" className="title-section">
        Text of the law
      </h2>
      <p
        id="statute-text"
        className={`mt-4 max-w-[62ch] whitespace-pre-line break-words font-serif text-[18px] leading-[30px] text-ink-900 ${
          folded ? "max-lg:line-clamp-4 print:line-clamp-none" : ""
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
          className="btn-secondary mt-4 lg:hidden print:hidden"
        >
          {folded ? "View the full text of the law" : "Show less"}
          <ChevronDownIcon className={`h-4 w-4 shrink-0 ${folded ? "" : "rotate-180"}`} />
        </button>
      )}
    </section>
  );
}
