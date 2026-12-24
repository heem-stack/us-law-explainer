"use client";

import { useId, useState } from "react";
import { ReadAloudButton } from "./ReadAloudButton";

type ReadingLevel = "plain" | "original";

/**
 * The plain-language panel: a human-reviewed, 4th-6th grade summary with a
 * toggle to see the original statute text, plus read-aloud.
 *
 * Hard rule from docs/mvp-tech-spec.md §9: this is visually and
 * structurally separate from LegalStatusBadge.tsx and DisparityPanel.tsx.
 */
export function PlainLanguagePanel({
  plainLanguageSummary,
  readingGradeLevel,
  originalText,
}: {
  plainLanguageSummary: string;
  readingGradeLevel: number;
  originalText: string;
}) {
  const [level, setLevel] = useState<ReadingLevel>("plain");
  const groupId = useId();
  const displayedText = level === "plain" ? plainLanguageSummary : originalText;

  return (
    <section aria-labelledby="plain-language-heading" className="rounded-lg border-2 border-blue-200 bg-blue-50 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="plain-language-heading" className="text-sm font-semibold uppercase tracking-wide text-blue-800">
          What this law means
        </h2>

        <fieldset className="flex items-center gap-1 rounded-md border border-blue-300 bg-white p-1">
          <legend className="sr-only">Reading level</legend>
          <ReadingLevelOption
            id={`${groupId}-plain`}
            name={`${groupId}-level`}
            checked={level === "plain"}
            onChange={() => setLevel("plain")}
          >
            Simple
            <span className="sr-only"> (about a {Math.round(readingGradeLevel)}th-grade reading level)</span>
          </ReadingLevelOption>
          <ReadingLevelOption
            id={`${groupId}-original`}
            name={`${groupId}-level`}
            checked={level === "original"}
            onChange={() => setLevel("original")}
          >
            Original legal text
          </ReadingLevelOption>
        </fieldset>
      </div>

      <p className="mt-4 whitespace-pre-line text-lg leading-relaxed text-slate-900">{displayedText}</p>

      {level === "plain" && (
        <p className="mt-2 text-sm text-blue-800">
          Written at about a {Math.round(readingGradeLevel)}th-grade reading level and reviewed by a human editor.
        </p>
      )}

      <div className="mt-4">
        <ReadAloudButton text={displayedText} label={level === "plain" ? "the simple explanation" : "the original text"} />
      </div>
    </section>
  );
}

function ReadingLevelOption({
  id,
  name,
  checked,
  onChange,
  children,
}: {
  id: string;
  name: string;
  checked: boolean;
  onChange: () => void;
  children: React.ReactNode;
}) {
  return (
    <label
      htmlFor={id}
      className={`cursor-pointer rounded px-3 py-1 text-sm font-medium transition-colors has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-blue-700 ${
        checked ? "bg-blue-700 text-white" : "text-blue-800 hover:bg-blue-100"
      }`}
    >
      <input
        id={id}
        type="radio"
        name={name}
        checked={checked}
        onChange={onChange}
        className="sr-only"
      />
      {children}
    </label>
  );
}
