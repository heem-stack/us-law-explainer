"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { startTransition } from "react";

/** Shown when the law database can't be reached. */
export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  const router = useRouter();
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 sm:px-6">
      <h1 className="text-[32px] font-bold leading-[40px] text-ink-900">Something went wrong loading this</h1>
      <p className="mt-2 text-ink-700">
        We couldn&apos;t reach the law database just now. The problem is on our side, not with your search.
      </p>
      <div className="mt-6 flex flex-wrap items-center gap-4">
        <button
          type="button"
          onClick={() =>
            startTransition(() => {
              router.refresh();
              reset();
            })
          }
          className="rounded-md bg-accent-600 px-5 py-2.5 font-semibold text-white hover:bg-accent-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-700"
        >
          Try again
        </button>
        <Link href="/" className="font-medium text-accent-600 underline underline-offset-2">
          Back to home
        </Link>
      </div>
    </div>
  );
}
