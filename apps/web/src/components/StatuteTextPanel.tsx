import { ChevronDownIcon } from "./icons";

/**
 * Panel B — verbatim Statute Text, per docs/design-system.md §5.1: its own
 * surface-1 card, set in the statute (serif) type, always visible
 * alongside Panel A on desktop. On mobile it's collapsed under a
 * disclosure by default (§5.3) since the plain-language summary is the
 * primary reading path on small screens.
 *
 * Rendered twice (one per breakpoint, each hidden/shown with a plain
 * `hidden`/`lg:*` utility pair) rather than relying on CSS to override a
 * closed <details>'s native content-hiding behavior at the lg breakpoint —
 * that override is not reliably stylable across browsers, so two explicit
 * markup paths is the robust choice over a clever one.
 */
export function StatuteTextPanel({ originalText }: { originalText: string }) {
  return (
    <section aria-labelledby="statute-text-heading" className="rounded-md border border-border-subtle bg-surface-1 p-6">
      <h2 id="statute-text-heading" className="text-[24px] font-bold leading-[32px] text-ink-900">
        Statute Text
      </h2>

      {/* Desktop: always visible. */}
      <p className="mt-3 hidden max-w-[68ch] whitespace-pre-line font-serif text-[17px] leading-[27px] text-ink-700 lg:block">
        {originalText}
      </p>

      {/* Mobile: collapsed under a disclosure by default. */}
      <details className="group mt-3 lg:hidden">
        <summary className="flex cursor-pointer list-none items-center gap-1 text-[14px] font-medium text-accent-600 underline underline-offset-2">
          View full statute text
          <ChevronDownIcon className="h-4 w-4 shrink-0 transition-transform group-open:rotate-180" />
        </summary>
        <p className="mt-3 max-w-[68ch] whitespace-pre-line font-serif text-[17px] leading-[27px] text-ink-700">
          {originalText}
        </p>
      </details>
    </section>
  );
}
