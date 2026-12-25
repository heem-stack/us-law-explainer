import Link from "next/link";
import { usingSampleData } from "@/lib/api/client";

/** One line on every page about what this site does and doesn't hold. */
export function SiteNotice() {
  return (
    <div className="border-b border-border-strong bg-surface-2">
      <p className="mx-auto max-w-5xl px-4 py-2 text-[13px] font-medium leading-[18px] text-ink-900 sm:px-6">
        {usingSampleData ? (
          <>
            <strong>Sample mode:</strong> this copy of the site shows a few example laws, not a real database. Do
            not rely on it.
          </>
        ) : (
          <>
            This site does not hold every U.S. law.{" "}
            <Link href="/coverage" className="text-accent-600 underline underline-offset-2">
              See what we have
            </Link>
            . If you can&apos;t find a law here, it may still exist. Check the source before you rely on anything you
            read.
          </>
        )}
      </p>
    </div>
  );
}
