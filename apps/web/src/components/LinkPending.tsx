"use client";

import { useLinkStatus } from "next/link";

/** Inside a link: says so while the page it opens is on its way. Law pages
 * can't show a loading screen first (see README, "Search engines"). */
export function LinkPending() {
  const { pending } = useLinkStatus();
  return pending && <span role="status" className="ml-2 text-[15px] text-ink-500">Loading&hellip;</span>;
}
