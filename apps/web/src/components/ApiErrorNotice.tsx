import Link from "next/link";

/**
 * Shown instead of a raw crash when a Server Component's call to the API
 * client throws. Found live: an uncaught fetch error inside an async
 * Server Component crashes the whole page render (a blank "This page
 * couldn't load" with no way back) -- a backend hiccup should never do
 * that to a visitor. Neutral styling only, consistent with
 * LocalLawStub/DemoDataBanner -- this is a system notice, not a
 * legal-status claim, so it never borrows status-* colors.
 */
export function ApiErrorNotice({ message }: { message?: string }) {
  return (
    <section
      aria-labelledby="api-error-heading"
      className="rounded-md border border-border-subtle bg-surface-1 p-6"
    >
      <h2 id="api-error-heading" className="text-[24px] font-bold leading-[32px] text-ink-900">
        Something went wrong loading this
      </h2>
      <p className="mt-2 text-ink-700">
        {message ?? "We couldn't reach the law database just now."} This is a temporary problem on our
        end, not something wrong with your search.
      </p>
      <Link
        href="/"
        className="mt-4 inline-block font-medium text-accent-600 underline underline-offset-2"
      >
        Back to home
      </Link>
    </section>
  );
}
