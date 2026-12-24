/**
 * County/city ordinances are explicitly out of scope for MVP
 * (docs/mvp-tech-spec.md §1.2, §9): no vendor-neutral bulk API spans
 * Municode / American Legal Publishing / General Code / Code Publishing
 * Co. (docs/research-report.md), so instead of ingesting local text we
 * link out to where a reader can look it up themselves, with a clear
 * disclaimer that this platform hasn't verified that content.
 */
export function LocalLawStub({ query }: { query?: string }) {
  return (
    <section
      aria-labelledby="local-law-heading"
      className="rounded-lg border-2 border-amber-300 bg-amber-50 p-6"
    >
      <h2 id="local-law-heading" className="text-xl font-bold text-amber-900">
        Local laws aren&apos;t covered by this platform yet
      </h2>
      <p className="mt-2 text-slate-800">
        {query ? (
          <>
            Your search for <strong>&ldquo;{query}&rdquo;</strong> looks like it&apos;s about a county or
            city law.
          </>
        ) : (
          "County and municipal ordinances aren't in this platform's database yet."
        )}{" "}
        We only cover federal and state law right now. Most city and county laws are hosted by one of a
        few outside services — try one of these instead:
      </p>
      <ul className="mt-4 space-y-2">
        <li>
          <a
            href="https://library.municode.com/"
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-blue-700 underline underline-offset-2 hover:text-blue-900"
          >
            Municode Library
          </a>{" "}
          — search by state, then county or city.
        </li>
        <li>
          <a
            href="https://codelibrary.amlegal.com/"
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-blue-700 underline underline-offset-2 hover:text-blue-900"
          >
            American Legal Publishing Code Library
          </a>{" "}
          — another common host for local ordinances.
        </li>
      </ul>
      <p className="mt-4 text-sm text-amber-900">
        <strong>Not verified by this platform:</strong> those sites are run by outside companies.
        We haven&apos;t reviewed their content for accuracy or currency.
      </p>
    </section>
  );
}
