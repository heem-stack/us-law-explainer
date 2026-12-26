import Link from "next/link";
import type { Law } from "@/lib/api/types";
import { ordinal } from "@/lib/format";
import { ReadAloudButton } from "./ReadAloudButton";

/**
 * Panel A (docs/design-system.md §5.1), with read-aloud beside its heading (§7.3).
 *
 * There is one reviewed summary per law, so there is no Standard/Simple
 * switch: a control with nothing to switch to reads as broken.
 */
export function PlainLanguagePanel({ summary }: { summary: Law["summary"] }) {
  return (
    <section aria-labelledby="plain-language-heading" className="py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="plain-language-heading" className="title-section">
          Plain-language summary
        </h2>
        {summary && (
          <div className="flex gap-2 print:hidden">
            <ReadAloudButton text={summary.text} />
          </div>
        )}
      </div>
      {summary ? (
        <>
          <p className="mt-4 max-w-[62ch] whitespace-pre-line text-[19px] leading-[31px] text-ink-900">{summary.text}</p>
          <p className="mt-4 text-[15px] text-ink-500">
            {summary.gradeLevel !== null &&
              `Written at about a ${ordinal(Math.max(1, Math.round(summary.gradeLevel)))}-grade reading level. `}
            A person checked it before we published it. It is a guide, not the law or legal advice, and it can leave out
            exceptions.{" "}
            <Link href="/terms#summaries" className="link">
              How we make summaries
            </Link>
          </p>
        </>
      ) : (
        <p className="mt-3 max-w-[62ch]">
          We don&apos;t have a plain-language summary of this law. You can read the law&apos;s own words below.
        </p>
      )}
    </section>
  );
}
