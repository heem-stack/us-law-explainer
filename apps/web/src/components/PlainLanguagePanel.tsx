import { ReadAloudButton } from "./ReadAloudButton";

/**
 * Panel A — Plain-Language Summary, plus its utility row (reading-level
 * indicator + read-aloud), per docs/design-system.md §5.1 and §7.3: both
 * controls live directly above Panel A, scoped to it, never floating or
 * in a global menu.
 *
 * Bug fix (found during the apps/web QA pass): this used to render a
 * Standard/Simple *toggle* whose active tab changed on click but whose
 * displayed text never did — a non-functional control that looked
 * interactive ("ghost button"). The current data model
 * (apps/api/app/models/plain_language_summary.py, matching
 * docs/mvp-tech-spec.md §4) stores exactly one human-reviewed summary per
 * statute version, not two independently reviewed reading levels, so
 * there is nothing real for a second option to switch to. Per
 * docs/mvp-tech-spec.md §6's hard rule that only human-reviewed content
 * is ever shown, this component must not fabricate a second "simple"
 * version on the fly — that would be exactly the kind of unreviewed
 * content the review-gate rule exists to prevent.
 *
 * So instead of a dead toggle, this now shows a single, honest "Standard"
 * indicator (not a button — nothing to click, nothing to switch). Once a
 * second, independently human-reviewed reading level exists in the data
 * model, re-introduce a Standard/Simple segmented control here and wire
 * each option to its own real summary text.
 */
export function PlainLanguagePanel({
  plainLanguageSummary,
  readingGradeLevel,
}: {
  plainLanguageSummary: string;
  readingGradeLevel: number;
}) {
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <span className="inline-flex h-8 items-center rounded-md border border-border-subtle bg-accent-100 px-3 text-[14px] font-medium text-accent-600">
          Standard
        </span>

        <ReadAloudButton text={plainLanguageSummary} />
      </div>

      <section aria-labelledby="plain-language-heading" className="rounded-md border border-border-subtle bg-surface-0 p-6 shadow-[0_4px_12px_rgba(20,33,61,0.06)]">
        <h2 id="plain-language-heading" className="text-[24px] font-bold leading-[32px] text-ink-900">
          Plain-Language Summary
        </h2>
        <p className="mt-3 max-w-[70ch] text-[18px] leading-[29px] text-ink-700">{plainLanguageSummary}</p>
        <p className="mt-3 text-[13px] font-medium leading-[18px] text-ink-500">
          Written at about a {Math.round(readingGradeLevel)}th-grade reading level and reviewed by a human editor.
        </p>
      </section>
    </div>
  );
}
