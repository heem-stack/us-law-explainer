"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { startTransition } from "react";

/** Shown when the law database can't be reached. */
export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  const router = useRouter();
  return (
    <div className="wrap py-12 sm:py-16">
      <h1 className="title-page">Something went wrong</h1>
      <p className="mt-3 max-w-[60ch] text-[18px] leading-[28px]">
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
          className="btn-primary"
        >
          Try again
        </button>
        <Link href="/" className="link">
          Go to the home page
        </Link>
      </div>
    </div>
  );
}
