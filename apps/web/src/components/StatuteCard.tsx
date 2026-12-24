import Link from "next/link";
import type { StatuteSummary } from "@/lib/api/types";
import { legalStatusListLabel } from "./LegalStatusBadge";

export function StatuteCard({ statute }: { statute: StatuteSummary }) {
  return (
    <li className="rounded-md border border-border-subtle bg-surface-0 p-5 shadow-[0_4px_12px_rgba(20,33,61,0.06)] hover:border-border-strong">
      <Link
        href={`/statute/${statute.id}`}
        className="group block rounded-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-serif text-[14px] font-medium text-ink-500">{statute.citation}</span>
          <span className="text-[13px] font-medium leading-[18px] text-ink-500">
            · {legalStatusListLabel(statute.legalStatus)}
          </span>
        </div>
        <h3 className="mt-1 text-[20px] font-semibold leading-[28px] text-ink-900 group-hover:text-accent-600 group-hover:underline">
          {statute.heading}
        </h3>
        <p className="mt-1 text-[13px] font-medium leading-[18px] text-ink-500">
          {statute.jurisdiction.name} · {statute.topics.join(", ")}
        </p>
        <p className="mt-2 text-ink-700">{statute.snippet}</p>
      </Link>
    </li>
  );
}
