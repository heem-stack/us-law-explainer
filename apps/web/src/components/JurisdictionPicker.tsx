import Link from "next/link";
import { US_REGIONS } from "@/lib/us-states";

/**
 * "Federal → state" jurisdiction picker. County/city are out of scope for
 * MVP (docs/mvp-tech-spec.md §1.2), so this picker stops at the state
 * level and links out to the local-law stub instead of pretending to
 * cover anything below it.
 */
export function JurisdictionPicker() {
  return (
    <div>
      <h2 className="text-xl font-bold text-slate-900">Browse by jurisdiction</h2>
      <p className="mt-1 text-slate-700">
        Pick federal law, or a state. Looking for county or city law?{" "}
        <Link href="/local-law" className="font-medium text-blue-700 underline underline-offset-2">
          See local-law options
        </Link>
        .
      </p>

      <Link
        href="/search?jurisdiction=us"
        className="mt-4 inline-flex rounded-md border-2 border-blue-700 bg-blue-50 px-4 py-3 text-base font-semibold text-blue-900 hover:bg-blue-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
      >
        Federal law (U.S. Code &amp; regulations)
      </Link>

      <div className="mt-6 grid grid-cols-1 gap-6 sm:grid-cols-2">
        {US_REGIONS.map((region) => (
          <div key={region.name}>
            <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-slate-600">
              {region.name}
            </h3>
            <ul className="flex flex-wrap gap-2">
              {region.states.map((state) => (
                <li key={state.code}>
                  <Link
                    href={`/search?jurisdiction=${state.code.toLowerCase()}`}
                    aria-label={state.name}
                    title={state.name}
                    className="inline-block rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-800 hover:border-blue-700 hover:text-blue-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
                  >
                    {state.code}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </div>
  );
}
