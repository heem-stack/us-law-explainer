import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { apiClient } from "@/lib/api/client";
import { STATES } from "@/lib/us-states";
import { ExternalLink } from "./ExternalLink";

const ROW =
  "flex min-h-11 items-center rounded-md border border-border-strong bg-surface-0 px-3 font-medium text-accent-600 hover:bg-accent-100 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600";

/**
 * Federal, then the states, then DC, as a plain list (docs/design-system.md
 * §6.6). A state we hold nothing for links to its own site instead of to an
 * empty page here.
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
      <ul className="mt-4">
        <li>
          <Link href="/search?jurisdiction=us" className={ROW}>
            Federal law (U.S. Code &amp; regulations)
          </Link>
        </li>
      </ul>
      <Suspense fallback={<StateList />}>
        <StateListWithCoverage />
      </Suspense>
    </div>
  );
}

async function StateListWithCoverage() {
  await connection();
  let covered: Set<string> | undefined;
  try {
    const jurisdictions = await apiClient.getJurisdictions();
    covered = new Set(jurisdictions.filter((j) => j.hasLaws).map((j) => j.abbreviation ?? ""));
  } catch (error) {
    // The list still works without knowing: each state's page says what it has.
    console.error("[home] could not load coverage:", error);
  }
  return <StateList covered={covered} />;
}

function StateList({ covered }: { covered?: Set<string> }) {
  const here = STATES.filter((s) => !covered || covered.has(s.code));
  const elsewhere = STATES.filter((s) => covered && !covered.has(s.code));
  return (
    <>
      <ul className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {here.map((state) => (
          <li key={state.code}>
            <Link href={`/search?jurisdiction=${state.code.toLowerCase()}`} className={ROW}>
              {state.name}
            </Link>
          </li>
        ))}
      </ul>
      {elsewhere.length > 0 && (
        <>
          <h3 className="mt-6 text-[16px] font-semibold text-ink-900">States we don&apos;t have yet</h3>
          <p className="mt-1 text-ink-700">These links leave this site and go to the state&apos;s own law pages.</p>
          <ul className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 text-[14px] sm:grid-cols-3 lg:grid-cols-4">
            {elsewhere.map((state) => (
              <li key={state.code}>
                <ExternalLink href={state.codeUrl}>{state.name}</ExternalLink>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
