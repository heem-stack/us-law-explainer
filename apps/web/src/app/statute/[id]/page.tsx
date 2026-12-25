import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { CopyCitationButton } from "@/components/CopyCitationButton";
import { CourtRulings } from "@/components/CourtRulings";
import { DisparityPanel } from "@/components/DisparityPanel";
import { ExternalLink } from "@/components/ExternalLink";
import { LawList } from "@/components/LawList";
import { LegalStatusBadge } from "@/components/LegalStatusBadge";
import { Pager } from "@/components/Pager";
import { PlainLanguagePanel } from "@/components/PlainLanguagePanel";
import { StatuteTextPanel } from "@/components/StatuteTextPanel";
import { apiClient } from "@/lib/api/client";
import type { CurrentText, Law, LawVersion, RelatedLaw } from "@/lib/api/types";
import { describeStart, formatDate, shortCitation } from "@/lib/format";
import { pageParam, param, type SearchParams } from "@/lib/params";

const LINK = "font-medium text-accent-600 underline underline-offset-2";
const HEADING = "text-[24px] font-bold leading-[32px] text-ink-900";
const FOLD_ABOVE_CHARS = 400;

interface Props {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}

// One request for both the page and its title.
const getLaw = cache((id: string, versionId?: string) => apiClient.getLaw(id, versionId));

async function load({ params, searchParams }: Props) {
  const query = await searchParams;
  const law = await getLaw((await params).id, param(query.version) || undefined);
  return { law, page: pageParam(query.page) };
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  const { law } = await load(props);
  return { title: law ? `${law.citation} | US Law Explainer` : "Not found | US Law Explainer" };
}

export default async function LawPage(props: Props) {
  const { law, page } = await load(props);
  if (!law) notFound();

  const { version } = law;
  const [versions, contents] = await Promise.all([
    version ? apiClient.getLawVersions(law.id) : [],
    // A law with text can still have parts of its own, such as subsections.
    apiClient.listCode(law.jurisdiction.id, law.id, page),
  ]);

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <Breadcrumb law={law} />

      {version && !version.isCurrent && (
        <p className="mb-6 rounded-md border border-border-strong bg-surface-2 p-4 text-ink-900">
          {new Date(version.startDate) > new Date()
            ? "You are reading a version of this law that has not taken effect yet."
            : "You are reading an earlier version of this law."}{" "}
          <Link href={`/statute/${law.id}`} className={LINK}>
            Go to the current version
          </Link>
          .
        </p>
      )}

      <div className="flex flex-col gap-3 border-b border-border-subtle pb-6 lg:flex-row lg:items-start lg:justify-between">
        <div>
          {law.heading && <p className="font-serif text-[17px] text-ink-500">{law.citation}</p>}
          <h1 className="mt-1 font-serif text-[32px] font-bold leading-[40px] text-ink-900">
            {law.heading ?? law.citation}
          </h1>
          <p className="mt-1 text-[14px] text-ink-500">
            {law.jurisdiction.name}
            {version && ` · ${describeStart(version)}`}
            {law.sourceUrl && (
              <>
                {" · "}
                <ExternalLink href={law.sourceUrl}>See the source</ExternalLink>
              </>
            )}
            {" · "}
            <CopyCitationButton citation={law.citation} />
          </p>
        </div>
        {version && (
          <div className="shrink-0 lg:max-w-xs lg:pt-1">
            <LegalStatusBadge
              status={version.status}
              rulings={law.rulings}
              droppedFromSource={version.droppedFromSource}
            />
          </div>
        )}
      </div>

      {/* Panels A and B are about the law itself. The disparity panel is kept
          apart from them and from the badge: docs/design-system.md §5. */}
      {version && (
        <>
          <div className={`mt-8 grid grid-cols-1 gap-6 ${law.summary ? "lg:grid-cols-2" : ""}`}>
            <PlainLanguagePanel summary={law.summary} />
            <StatuteTextPanel
              key={version.id}
              text={version.text}
              startFolded={law.summary !== null && version.text.length > FOLD_ABOVE_CHARS}
            />
          </div>
          {version.source && <TextSource source={version.source} hasLink={law.sourceUrl !== null} />}
          <div className="mt-6">
            <CourtRulings rulings={law.rulings} />
          </div>
        </>
      )}

      {(contents.items.length > 0 || page > 1 || !version) && (
        <section aria-labelledby="contents-heading" className="mt-8">
          <h2 id="contents-heading" className={HEADING}>
            What&apos;s Inside
          </h2>
          {contents.items.length > 0 ? (
            <LawList laws={contents.items} />
          ) : (
            <p className="mt-3 text-ink-700">
              {page > 1 ? "There is nothing more on this page." : "We don't have the laws in this part yet."}
            </p>
          )}
          <Pager path={`/statute/${law.id}`} page={page} hasMore={contents.hasMore} />
        </section>
      )}

      <RelatedLaws laws={law.relatedLaws} />
      <Versions lawId={law.id} shownId={version?.id} versions={versions} />

      {version && (
        <div className="mt-8 pt-8">
          <DisparityPanel findings={law.disparityFindings} />
        </div>
      )}
    </div>
  );
}

function Breadcrumb({ law }: { law: Law }) {
  const { abbreviation, name } = law.jurisdiction;
  return (
    <nav aria-label="Where this law sits" className="mb-6 text-[14px] text-ink-500">
      <ol className="flex flex-wrap gap-x-2 gap-y-1">
        <li>
          {abbreviation ? (
            <Link href={`/search?jurisdiction=${abbreviation.toLowerCase()}`} className={LINK}>
              {name}
            </Link>
          ) : (
            name
          )}
        </li>
        {law.ancestors.map((a) => (
          <li key={a.id}>
            <span aria-hidden="true">› </span>
            <Link href={`/statute/${a.id}`} className={LINK}>
              {shortCitation(a.citation)}
              {a.heading && `: ${a.heading}`}
            </Link>
          </li>
        ))}
        <li aria-current="page">
          <span aria-hidden="true">› </span>
          {shortCitation(law.citation)}
        </li>
      </ol>
    </nav>
  );
}

/** Where the text came from, with the credit its license asks for. */
function TextSource({ source, hasLink }: { source: NonNullable<CurrentText["source"]>; hasLink: boolean }) {
  return (
    <section aria-labelledby="source-heading" className="mt-3 text-[14px] text-ink-700">
      <h2 id="source-heading" className="font-semibold text-ink-900">
        Where this text comes from
      </h2>
      <p className="mt-1 max-w-[80ch] break-words">
        {source.name}, {source.publisher}.{" "}
        {source.isOfficial
          ? "This is an official source."
          : `This is not an official copy.${hasLink ? " Check it against the source linked above." : ""}`}
        {source.copiedOn && ` Copied ${formatDate(source.copiedOn)}.`}
        {source.currencyNote && ` The publisher's note on dates: ${source.currencyNote}`}
      </p>
      {source.attribution && <p className="mt-1 max-w-[80ch] break-words">Credit: {source.attribution}</p>}
    </section>
  );
}

function RelatedLaws({ laws }: { laws: RelatedLaw[] }) {
  const groups = [
    { label: "This law mentions", laws: laws.filter((l) => l.direction === "outgoing") },
    { label: "Laws that mention this one", laws: laws.filter((l) => l.direction === "incoming") },
  ].filter((g) => g.laws.length > 0);
  if (groups.length === 0) return null;
  return (
    <section aria-labelledby="related-heading" className="mt-8">
      <h2 id="related-heading" className={HEADING}>
        Related Laws
      </h2>
      {groups.map((group) => (
        <div key={group.label}>
          <h3 className="mt-4 text-[16px] font-semibold text-ink-900">{group.label}</h3>
          <LawList laws={group.laws} />
        </div>
      ))}
    </section>
  );
}

function Versions({ lawId, shownId, versions }: { lawId: string; shownId?: string; versions: LawVersion[] }) {
  if (versions.length < 2) return null;
  return (
    <section aria-labelledby="versions-heading" className="mt-8">
      <h2 id="versions-heading" className={HEADING}>
        Versions We Have
      </h2>
      <ul className="mt-3 space-y-2 text-ink-700">
        {versions.map((v) => {
          const start = v.startDateIsOfficial ? formatDate(v.startDate) : `As of ${formatDate(v.startDate)}`;
          const label = v.endDate
            ? `${start} to ${formatDate(v.endDate)}`
            : new Date(v.startDate) > new Date()
              ? `Starting ${start}`
              : v.startDateIsOfficial
                ? `${start} to now`
                : start;
          return (
            <li key={v.id}>
              {v.id === shownId ? (
                <strong className="text-ink-900">{label} (you are reading this one)</strong>
              ) : (
                <Link href={`/statute/${lawId}?version=${v.id}`} className={LINK}>
                  {label}
                </Link>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
