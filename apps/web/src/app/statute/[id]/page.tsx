import { notFound } from "next/navigation";
import { apiClient } from "@/lib/api/client";
import { PlainLanguagePanel } from "@/components/PlainLanguagePanel";
import { StatuteTextPanel } from "@/components/StatuteTextPanel";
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
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      {/* Citation header: statute (serif) type, badge inline top-right on desktop. */}
      <div className="flex flex-col gap-3 border-b border-border-subtle pb-6 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <p className="font-serif text-[17px] text-ink-500">{statute.citation}</p>
          <h1 className="mt-1 font-serif text-[32px] font-bold leading-[40px] text-ink-900">{statute.heading}</h1>
          <p className="mt-1 text-[14px] text-ink-500">
            {statute.jurisdiction.name}
            {" · Effective "}
            {new Intl.DateTimeFormat("en-US", { dateStyle: "long" }).format(new Date(statute.effectiveDate))}
            {" · "}
            <a
              href={statute.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-accent-600 underline underline-offset-2"
            >
              View official source
            </a>
          </p>
        </div>
        <div className="lg:pt-1">
          <LegalStatusBadge legalStatus={statute.legalStatus} />
        </div>
      </div>

      {/*
        Three visually and structurally separate regions, per the hard
        product rule in docs/design-system.md §5 / docs/mvp-tech-spec.md §9:
        Panel A (plain-language) and Panel B (verbatim statute text) sit
        side by side; Panel C (disparities) is full-width, with a ≥32px
        gap and its own surface-1 tint, and never shares styling, color,
        or a score with the legal-status badge above.
      */}
      <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <PlainLanguagePanel
          plainLanguageSummary={statute.plainLanguageSummary}
          readingGradeLevel={statute.readingGradeLevel}
        />
        <StatuteTextPanel originalText={statute.originalText} />
      </div>

      <div className="mt-8 pt-8">
        <DisparityPanel findings={statute.disparityFindings} />
      </div>
    </div>
  );
}
