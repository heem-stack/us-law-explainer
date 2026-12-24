import Link from "next/link";
import type { StatuteSummary } from "@/lib/api/types";

const STATUS_PILL: Record<string, { label: string; className: string }> = {
  active: { label: "Current and enforced", className: "bg-green-100 text-green-900" },
  amended: { label: "Current and enforced", className: "bg-green-100 text-green-900" },
  repealed: { label: "Repealed", className: "bg-slate-200 text-slate-800" },
  superseded: { label: "Superseded", className: "bg-slate-200 text-slate-800" },
};

export function StatuteCard({ statute }: { statute: StatuteSummary }) {
  const hasCourtImpact =
    statute.legalStatus.caseImpact?.impactType === "struck_down_whole" ||
    statute.legalStatus.caseImpact?.impactType === "struck_down_in_part";
  const pill = hasCourtImpact
    ? { label: "Zombie law — struck down", className: "bg-slate-200 text-slate-800" }
    : STATUS_PILL[statute.legalStatus.statuteStatus];

  return (
    <li className="rounded-lg border border-slate-300 p-5 hover:border-blue-700">
      <Link
        href={`/statute/${statute.id}`}
        className="group block rounded-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold text-slate-500">{statute.citation}</span>
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${pill.className}`}>{pill.label}</span>
        </div>
        <h3 className="mt-1 text-lg font-bold text-slate-900 group-hover:text-blue-700 group-hover:underline">
          {statute.heading}
        </h3>
        <p className="mt-1 text-sm text-slate-600">
          {statute.jurisdiction.name} · {statute.topics.join(", ")}
        </p>
        <p className="mt-2 text-slate-700">{statute.snippet}</p>
      </Link>
    </li>
  );
}
