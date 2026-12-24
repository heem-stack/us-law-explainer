import { notFound } from "next/navigation";
import { apiClient } from "@/lib/api/client";
import { PlainLanguagePanel } from "@/components/PlainLanguagePanel";
import { LegalStatusBadge } from "@/components/LegalStatusBadge";
import { DisparityPanel } from "@/components/DisparityPanel";

interface StatutePageProps {
  params: Promise<{ id: string }>;
}

export async function generateMetadata({ params }: StatutePageProps) {
  const { id } = await params;
  const statute = await apiClient.getStatute(id);
  return { title: statute ? `${statute.citation} | US Law Explainer` : "Not found | US Law Explainer" };
}

export default async function StatutePage({ params }: StatutePageProps) {
  const { id } = await params;
  const statute = await apiClient.getStatute(id);

  if (!statute) {
    notFound();
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <p className="text-sm font-semibold text-slate-500">{statute.citation}</p>
      <h1 className="mt-1 text-2xl font-extrabold text-slate-900 sm:text-3xl">{statute.heading}</h1>
      <p className="mt-1 text-slate-600">
        {statute.jurisdiction.name}
        {" · "}
        <a
          href={statute.sourceUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="text-blue-700 underline underline-offset-2 hover:text-blue-900"
        >
          View official source
        </a>
      </p>

      {/*
        Three visually and structurally separate panels, per the hard
        product rule in docs/mvp-tech-spec.md §9: plain-language text,
        legal-status badge (fact, sourced to a court holding), and the
        disparity panel (characterization, sourced to a named dataset)
        must never be merged into one score, badge, or sentence.
      */}
      <div className="mt-6 space-y-6">
        <PlainLanguagePanel
          plainLanguageSummary={statute.plainLanguageSummary}
          readingGradeLevel={statute.readingGradeLevel}
          originalText={statute.originalText}
        />
        <LegalStatusBadge legalStatus={statute.legalStatus} />
        <DisparityPanel findings={statute.disparityFindings} />
      </div>
    </div>
  );
}
