import type { Law } from "@/lib/api/types";
import { ordinal } from "@/lib/format";
import { ReadAloudButton } from "./ReadAloudButton";

/**
 * Panel A (docs/design-system.md §5.1), with read-aloud above it (§7.3).
 *
 * There is one reviewed summary per law, so there is no Standard/Simple
 * switch: a control with nothing to switch to reads as broken.
 */
export function PlainLanguagePanel({ summary }: { summary: Law["summary"] }) {
  return (
    <div>
      {summary && (
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <ReadAloudButton text={summary.text} />
        </div>
      )}
      <section
        aria-labelledby="plain-language-heading"
        className="rounded-md border border-border-subtle bg-surface-0 p-6 shadow-[0_4px_12px_rgba(20,33,61,0.06)]"
      >
        <h2 id="plain-language-heading" className="text-[24px] font-bold leading-[32px] text-ink-900">
          Plain-Language Summary
        </h2>
        {summary ? (
          <>
            <p className="mt-3 max-w-[70ch] whitespace-pre-line text-[18px] leading-[29px] text-ink-700">
              {summary.text}
            </p>
            <p className="mt-3 text-[13px] font-medium leading-[18px] text-ink-500">
              {summary.gradeLevel !== null &&
                `Written at about a ${ordinal(Math.max(1, Math.round(summary.gradeLevel)))}-grade reading level. `}
              Reviewed by a human editor.
            </p>
          </>
        ) : (
          <p className="mt-3 text-ink-700">
            We don&apos;t have a plain-language summary of this law. You can read the law&apos;s own words on this
            page.
          </p>
        )}
      </section>
    </div>
  );
}
