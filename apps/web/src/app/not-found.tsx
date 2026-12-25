import type { Metadata } from "next";
import Link from "next/link";
import { SearchBar } from "@/components/SearchBar";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <div className="wrap py-12 sm:py-16">
      <h1 className="title-page">We couldn&apos;t find that page</h1>
      <p className="mt-3 max-w-[60ch] text-[18px] leading-[28px]">
        The address may be wrong, or the page may have moved. Search for the law, or{" "}
        <Link href="/" className="link">
          go to the home page
        </Link>
        .
      </p>
      <div className="mt-8 max-w-3xl">
        <SearchBar />
      </div>
    </div>
  );
}
