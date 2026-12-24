/**
 * Site-wide disclosure that every page currently shows static sample
 * data, not real, verified legal data. Added after a QA finding that the
 * live site presented mock data (apps/web/src/lib/api/mock-client.ts)
 * with nothing telling a visitor this isn't real law yet — a trust/
 * accuracy problem for a tool whose entire value proposition rests on
 * sourced accuracy (docs/research-report.md).
 *
 * Styled with the existing neutral palette only (no new hue introduced),
 * per docs/design-system.md §3's "no other hues anywhere in the product"
 * rule — this is a notice, not a legal-status badge, so it must not
 * borrow status-* colors either.
 */
export function DemoDataBanner() {
  return (
    <div className="border-b border-border-strong bg-surface-2">
      <p className="mx-auto max-w-5xl px-4 py-2 text-[13px] font-medium leading-[18px] text-ink-900 sm:px-6">
        <strong>Demo mode:</strong> this site currently shows a small set of illustrative sample
        statutes, not a complete or live legal database. Do not rely on anything shown here for a
        legal decision.
      </p>
    </div>
  );
}
