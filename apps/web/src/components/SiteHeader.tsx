import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="border-b border-border-subtle bg-surface-0">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <Link
          href="/"
          className="rounded-sm text-[18px] font-bold text-ink-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
        >
          US Law Explainer
        </Link>
        <nav aria-label="Primary">
          <ul className="flex gap-4 text-[14px] font-medium text-ink-700">
            <li>
              <Link
                href="/search"
                className="rounded-sm px-2 py-1 hover:text-accent-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
              >
                Search
              </Link>
            </li>
            <li>
              <Link
                href="/local-law"
                className="rounded-sm px-2 py-1 hover:text-accent-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
              >
                County &amp; City Law
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </header>
  );
}
