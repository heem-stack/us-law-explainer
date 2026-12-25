import Link from "next/link";
import { usingSampleData } from "@/lib/api/client";

/** One line above every page: who runs this site, and what it lacks. */
export function SiteNotice() {
  return (
    <aside aria-label="About this site" className="border-b border-border-subtle bg-surface-1 print:hidden">
      <p className="wrap py-2 text-[14px] leading-[20px] text-ink-700">
        {usingSampleData ? (
          <>
            <strong>Sample mode:</strong> this copy of the site shows a few example laws, not a real database. Do
            not rely on it.
          </>
        ) : (
          <>
            This is not a government website or a law firm, and it does not hold every U.S. law.{" "}
            <Link href="/coverage" className="link">
              See what we have
            </Link>
          </>
        )}
      </p>
    </aside>
  );
}
