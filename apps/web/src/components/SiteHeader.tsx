import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <Link
          href="/"
          className="rounded-sm text-lg font-bold text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
        >
          US Law Explainer
        </Link>
        <nav aria-label="Primary">
          <ul className="flex gap-4 text-sm font-medium text-slate-700">
            <li>
              <Link
                href="/search"
                className="rounded-sm px-2 py-1 hover:text-blue-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
              >
                Search
              </Link>
            </li>
            <li>
              <Link
                href="/local-law"
                className="rounded-sm px-2 py-1 hover:text-blue-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
              >
                County &amp; city law
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </header>
  );
}
