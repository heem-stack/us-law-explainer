import Link from "next/link";

/**
 * Route-scoped override of the generic not-found page, for exactly one
 * reason: the generic copy ("doesn't exist, or may have moved") is
 * sometimes false here. `getStatute` returns null in two different real
 * cases that look identical from here -- the id truly doesn't match any
 * statute, OR the statute exists but has no human-reviewed plain-language
 * summary yet (the hard rule in docs/mvp-tech-spec.md §6: unreviewed
 * content is never shown, so it's withheld, not missing). Found live:
 * several real ingested federal sections have `plain_language_summary:
 * null` and correctly 404 here, which the old copy misrepresented as
 * "doesn't exist." This copy is accurate either way instead.
 */
export default function StatuteNotFound() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 text-center sm:px-6">
      <h1 className="text-[32px] font-bold leading-[40px] text-ink-900">
        We don&apos;t have a ready page for this law yet
      </h1>
      <p className="mt-2 text-ink-700">
        Either this isn&apos;t in our database, or it&apos;s still being reviewed before we publish a
        plain-language explanation for it. Try searching instead.
      </p>
      <Link
        href="/search"
        className="mt-6 inline-block rounded-md bg-accent-600 px-5 py-2.5 font-semibold text-white hover:bg-accent-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-700"
      >
        Go to search
      </Link>
    </div>
  );
}
