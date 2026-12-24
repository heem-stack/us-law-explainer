/**
 * County/city ordinances are explicitly out of scope for MVP
 * (docs/mvp-tech-spec.md §1.2, §9): no vendor-neutral bulk API spans
 * Municode / American Legal Publishing / General Code / Code Publishing
 * Co. (docs/research-report.md), so instead of ingesting local text we
 * link out to where a reader can look it up themselves, with a clear
 * disclaimer that this platform hasn't verified that content. Styled per
 * docs/design-system.md §6.6: same card treatment as elsewhere, surface-1
 * background, plain outbound links, one-line meta-type disclaimer.
 */
export function LocalLawStub({ query }: { query?: string }) {
  return (
    <section
      aria-labelledby="local-law-heading"
      className="rounded-md border border-border-subtle bg-surface-1 p-6"
    >
      <h2 id="local-law-heading" className="text-[24px] font-bold leading-[32px] text-ink-900">
        Local laws aren&apos;t covered by this platform yet
      </h2>
      <p className="mt-2 text-ink-700">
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
            className="font-medium text-accent-600 underline underline-offset-2"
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
            className="font-medium text-accent-600 underline underline-offset-2"
          >
            American Legal Publishing Code Library
          </a>{" "}
          — another common host for local ordinances.
        </li>
      </ul>
      <p className="mt-4 text-[13px] font-medium leading-[18px] text-ink-500">
        Local laws aren&apos;t covered yet — this link leaves the platform and isn&apos;t verified by it.
      </p>
    </section>
  );
}
