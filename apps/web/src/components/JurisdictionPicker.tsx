import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { apiClient } from "@/lib/api/client";
import { STATES } from "@/lib/us-states";
import { ExternalLink } from "./ExternalLink";
import { Section } from "./Section";

const ENTRY = "link flex min-h-10 items-center py-1";

/**
 * Federal, then the states, then DC, as a plain list (docs/design-system.md
 * §6.6). A state we hold nothing for links to its own site instead of to an
 * empty page here.
 */
export function JurisdictionPicker() {
  return (
    <Section
      id="places"
      title="Browse by place"
      intro={
        <>
          Federal law applies everywhere in the country. Each state adds its own. For county and city law, see{" "}
          <Link href="/local-law" className="link">
            where to look
          </Link>
          .
        </>
      }
    >
      <p className="border-b border-border-subtle pb-4">
        <Link href="/search?jurisdiction=us" className="link text-[18px] font-semibold">
          Federal law
        </Link>
        <span className="mt-1 block">The Constitution, the U.S. Code and federal regulations</span>
      </p>
      <Suspense fallback={<StateList />}>
        <StateListWithCoverage />
      </Suspense>
    </Section>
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
      <ul className="mt-3 columns-2 gap-x-6 sm:columns-3 xl:columns-4">
        {here.map((state) => (
          <li key={state.code} className="break-inside-avoid">
            <Link href={`/search?jurisdiction=${state.code.toLowerCase()}`} className={ENTRY}>
              {state.name}
            </Link>
          </li>
        ))}
      </ul>
      {elsewhere.length > 0 && (
        <>
          <h3 className="mt-8 text-[18px] font-semibold text-ink-900">States we don&apos;t have yet</h3>
          <p className="mt-1">These links leave this site and go to each state&apos;s own law pages.</p>
          <ul className="mt-2 columns-2 gap-x-6 sm:columns-3 xl:columns-4">
            {elsewhere.map((state) => (
              <li key={state.code} className="flex min-h-10 break-inside-avoid items-center py-1">
                <ExternalLink href={state.codeUrl}>{state.name}</ExternalLink>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
