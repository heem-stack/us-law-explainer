import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 text-center sm:px-6">
      <h1 className="text-[32px] font-bold leading-[40px] text-ink-900">We couldn&apos;t find that page</h1>
      <p className="mt-2 text-ink-700">
        The law or page you&apos;re looking for doesn&apos;t exist, or may have moved.
      </p>
      <Link
        href="/"
        className="mt-6 inline-block rounded-md bg-accent-600 px-5 py-2.5 font-semibold text-white hover:bg-accent-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-700"
      >
        Back to home
      </Link>
      <p className="mt-6 text-ink-700">
        Or{" "}
        <Link href="/search" className="font-medium text-accent-600 underline underline-offset-2">
          search for a law
        </Link>
        .
      </p>
    </div>
  );
}
