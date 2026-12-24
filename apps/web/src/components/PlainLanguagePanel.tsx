"use client";

import { useId, useState } from "react";
import { ReadAloudButton } from "./ReadAloudButton";

type ReadingLevel = "standard" | "simple";

/**
 * Panel A — Plain-Language Summary, plus its utility row (reading-level
 * toggle + read-aloud), per docs/design-system.md §5.1 and §7.3: both
 * controls live directly above Panel A, scoped to it, never floating or
 * in a global menu.
 *
 * Note on the reading-level toggle: docs/design-system.md §7.3 specifies
 * two already-reviewed levels, "Standard" and "Simple." The current data
 * model (apps/api/app/models/plain_language_summary.py, matching
 * docs/mvp-tech-spec.md §4) stores exactly one human-reviewed summary per
 * statute version, not two independently reviewed levels — so both
 * options render the same summary text for now. The control is kept
 * (rather than removed) so the UI doesn't need to change again once a
 * second reviewed level exists; this is a placeholder affordance, not a
 * fabricated second reading level.
 */
export function PlainLanguagePanel({
  plainLanguageSummary,
  readingGradeLevel,
}: {
  plainLanguageSummary: string;
  readingGradeLevel: number;
}) {
  const [level, setLevel] = useState<ReadingLevel>("standard");
  const groupId = useId();

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-3" role="group" aria-label="Summary display options">
        <div className="inline-flex rounded-md border border-border-subtle bg-surface-0 p-0.5">
          <ReadingLevelOption
            id={`${groupId}-standard`}
            name={`${groupId}-level`}
            checked={level === "standard"}
            onChange={() => setLevel("standard")}
            ariaLabel="Switch to standard reading level"
          >
            Standard
          </ReadingLevelOption>
          <ReadingLevelOption
            id={`${groupId}-simple`}
            name={`${groupId}-level`}
            checked={level === "simple"}
            onChange={() => setLevel("simple")}
            ariaLabel="Switch to simple reading level"
          >
            Simple
          </ReadingLevelOption>
        </div>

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

function ReadingLevelOption({
  id,
  name,
  checked,
  onChange,
  ariaLabel,
  children,
}: {
  id: string;
  name: string;
  checked: boolean;
  onChange: () => void;
  ariaLabel: string;
  children: React.ReactNode;
}) {
  return (
    <label
      htmlFor={id}
      className={`cursor-pointer rounded px-3 py-1.5 text-[14px] font-medium transition-colors has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent-600 ${
        checked ? "bg-accent-100 text-accent-600" : "text-ink-700 hover:bg-surface-2"
      }`}
    >
      <input
        id={id}
        type="radio"
        name={name}
        checked={checked}
        onChange={onChange}
        aria-label={ariaLabel}
        className="sr-only"
      />
      {children}
    </label>
  );
}
