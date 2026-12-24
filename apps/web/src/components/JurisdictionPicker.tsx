import Link from "next/link";
import { STATES_ALPHABETICAL_THEN_DC } from "@/lib/us-states";

/**
 * "Federal → state" jurisdiction picker. Default view is a plain list,
 * per docs/design-system.md §6.6 — a map is an optional secondary view in
 * the full spec, not built here, since the list alone keeps the picker
 * fully usable without any graphical map rendering. County/city are out
 * of scope for MVP (docs/mvp-tech-spec.md §1.2); the list stops at state
 * level and points to the local-law stub instead.
 */
export function JurisdictionPicker() {
  return (
    <div>
      <h2 className="text-[24px] font-bold leading-[32px] text-ink-900">Browse by State</h2>
      <p className="mt-1 text-ink-700">
        Pick federal law, or a state. Looking for county or city law?{" "}
        <Link href="/local-law" className="font-medium text-accent-600 underline underline-offset-2">
          See local-law options
        </Link>
        .
      </p>

      <ul className="mt-4 space-y-1">
        <li>
          <Link
            href="/search?jurisdiction=us"
            className="flex h-10 items-center rounded-md border border-border-subtle bg-surface-0 px-3 font-semibold text-ink-900 hover:bg-accent-100 hover:text-accent-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
          >
            Federal law (U.S. Code &amp; regulations)
          </Link>
        </li>
      </ul>

      <ul className="mt-2 grid grid-cols-1 gap-1 sm:grid-cols-2 lg:grid-cols-3">
        {STATES_ALPHABETICAL_THEN_DC.map((state) => (
          <li key={state.code}>
            <Link
              href={`/search?jurisdiction=${state.code.toLowerCase()}`}
              className="flex h-10 items-center rounded-md px-3 text-ink-700 hover:bg-accent-100 hover:text-accent-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
            >
              {state.name}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
