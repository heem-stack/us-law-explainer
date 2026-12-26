import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { CopyCitationButton } from "@/components/CopyCitationButton";
import { CourtRulings } from "@/components/CourtRulings";
import { Credit } from "@/components/Credit";
import { DisparityPanel } from "@/components/DisparityPanel";
import { ExternalLink } from "@/components/ExternalLink";
import { JsonLd } from "@/components/JsonLd";
import { LawList } from "@/components/LawList";
import { LegalStatusBadge } from "@/components/LegalStatusBadge";
import { Pager } from "@/components/Pager";
import { PlainLanguagePanel } from "@/components/PlainLanguagePanel";
import { StatuteTextPanel } from "@/components/StatuteTextPanel";
import { apiClient } from "@/lib/api/client";
import type { CurrentText, Law, LawVersion, RelatedLaw, SameNumber } from "@/lib/api/types";
import { describeStart, formatDate, shortCitation } from "@/lib/format";
import { outsideToday } from "@/lib/legal-status";
import { href, pageParam, param, type SearchParams } from "@/lib/params";
import { lawDescription, lawJsonLd, lawTitle, pageMetadata } from "@/lib/seo";
import { CONTACT_EMAIL, SITE_URL } from "@/lib/site";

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
  const { law, page } = await load(props);
  if (!law) notFound();
  return pageMetadata({
    title: lawTitle(law) + (page > 1 ? `, page ${page}` : ""),
    description: lawDescription(law),
    path: href(`/statute/${law.id}`, { page: page > 1 ? page : undefined }),
    // Someone searching for a law should land on its current words.
    index: law.version?.isCurrent ?? true,
  });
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

  const source = version?.source;
  const showContents = contents.items.length > 0 || page > 1 || !version;

  return (
    <div className="wrap pt-6 sm:pt-8">
      {(!version || version.isCurrent) && <JsonLd data={lawJsonLd(law)} />}
      <Breadcrumb law={law} />

      {version && !version.isCurrent && (
        <p className="mb-8 bg-surface-2 p-4 text-[18px] leading-[28px] text-ink-900">
          {new Date(version.startDate) > new Date()
            ? "You are reading a version of this law that has not taken effect yet."
            : "You are reading an earlier version of this law."}{" "}
          <Link href={`/statute/${law.id}`} className="link">
            Go to the current version
          </Link>
          .
        </p>
      )}

      {version?.isCurrent && <ItsOwnDates version={version} sameNumber={law.sameNumber} />}

      <header className="border-b-2 border-ink-900 pb-6">
        <h1 className="font-serif text-[30px] font-bold leading-[38px] text-ink-900 sm:text-[40px] sm:leading-[48px]">
          {law.heading ?? law.citation}
        </h1>
        <p className="mt-2 text-[17px] leading-[26px]">
          {law.heading && (
            <>
              <span className="font-serif text-[18px] font-semibold text-ink-900">{law.citation}</span>
              {" · "}
            </>
          )}
          {law.jurisdiction.name}
          {version && !outsideToday(version) && (
            <>
              {" · "}
              <span>{describeStart(version)}</span>
            </>
          )}
        </p>
        <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3">
          {version && (
            <LegalStatusBadge
              status={version.status}
              rulings={law.rulings}
              droppedFromSource={version.droppedFromSource}
              stated={version}
            />
          )}
          <span className="flex flex-wrap items-center gap-x-6 gap-y-3 print:hidden">
            {law.sourceUrl && <ExternalLink href={law.sourceUrl}>See the source</ExternalLink>}
            <CopyCitationButton citation={law.citation} />
            <a href={reportHref(law)} className="link">
              Report a mistake
            </a>
          </span>
        </div>
      </header>

      {/* On a phone the source follows the text it is about. On a wide screen
          it sits beside it. Order and separation: docs/design-system.md §5. */}
      <div className="grid grid-cols-1 gap-x-16 lg:grid-cols-[minmax(0,1fr)_17rem] lg:grid-rows-[auto_1fr]">
        {version && (
          <div className="divide-y divide-border-subtle">
            <PlainLanguagePanel summary={law.summary} />
            <StatuteTextPanel
              key={version.id}
              text={version.text}
              startFolded={law.summary !== null && version.text.length > FOLD_ABOVE_CHARS}
            />
          </div>
        )}
        {source && (
          <aside className="border-t border-border-subtle pt-8 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:border-t-0">
            <TextSource source={source} hasLink={law.sourceUrl !== null} />
          </aside>
        )}
        <div className="divide-y divide-border-subtle lg:col-start-1">
          {version && (
            <div className="mt-8 border-t border-border-subtle lg:mt-0">
              <CourtRulings rulings={law.rulings} />
            </div>
          )}
          {showContents && (
            <section aria-labelledby="contents-heading" className="py-8">
              <h2 id="contents-heading" className="title-section">
                What&apos;s inside
              </h2>
              {contents.items.length > 0 ? (
                <LawList laws={contents.items} />
              ) : (
                <p className="mt-3">
                  {page > 1 ? "There is nothing more on this page." : "We don't have the laws in this part yet."}
                </p>
              )}
              <Pager path={`/statute/${law.id}`} page={page} hasMore={contents.hasMore} />
            </section>
          )}
          <RelatedLaws laws={law.relatedLaws} />
          <Versions lawId={law.id} shownId={version?.id} versions={versions} />
        </div>
      </div>

      {/* Never beside or inside the parts about the law itself. */}
      {version && (
        <div className="mt-12">
          <DisparityPanel findings={law.disparityFindings} />
        </div>
      )}
    </div>
  );
}

/** An email that already says which page it is about. */
function reportHref({ id, citation }: Law) {
  const subject = `Mistake on the page for ${citation}`;
  const body = `Page: ${SITE_URL}/statute/${id}\n\nWhat is wrong:\n\nWhere the right answer is published, if you know:\n`;
  return `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}

/** What the law's own words say about when it applies, and the other laws printed under its number. */
function ItsOwnDates({ version, sameNumber }: { version: CurrentText; sameNumber: SameNumber[] }) {
  const { statedStart, statedEnd } = version;
  const today = new Date().toISOString().slice(0, 10);
  const words = [
    statedStart && statedStart > today && `This law is not in effect yet. It says it starts on ${formatDate(statedStart)}.`,
    statedEnd &&
      (statedEnd <= today
        ? `This law says it ended on ${formatDate(statedEnd)}. Check the source to see if that date was changed.`
        : `This law says it ends on ${formatDate(statedEnd)}, unless lawmakers change that date.`),
  ].filter(Boolean);
  if (words.length === 0 && sameNumber.length === 0) return null;
  return (
    <div className="mb-8 bg-surface-2 p-4 text-[18px] leading-[28px] text-ink-900">
      {words.length > 0 && <p>{words.join(" ")}</p>}
      {sameNumber.length > 0 && (
        <>
          <p>{sameNumber.length === 1 ? "Another law has" : "Other laws have"} the same number:</p>
          <ul className="list-disc pl-6">
            {sameNumber.map((law) => (
              <li key={law.id}>
                <Link href={`/statute/${law.id}`} className="link">
                  {law.heading ?? law.citation}
                </Link>
                {describeStated(law)}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function describeStated(law: SameNumber): string {
  const outside = outsideToday(law);
  if (outside) return ` (${outside[0].toLowerCase()}${outside.slice(1)})`;
  if (law.statedEnd) return ` (in effect until ${formatDate(law.statedEnd)})`;
  return law.statedStart ? ` (in effect since ${formatDate(law.statedStart)})` : "";
}

function Breadcrumb({ law }: { law: Law }) {
  const { abbreviation, name } = law.jurisdiction;
  return (
    <nav aria-label="Where this law sits" className="mb-6 text-[15px] text-ink-500 print:hidden">
      <ol className="flex flex-wrap gap-x-2 gap-y-1.5">
        <li>
          {abbreviation ? (
            <Link href={`/search?jurisdiction=${abbreviation.toLowerCase()}`} className="link">
              {name}
            </Link>
          ) : (
            name
          )}
        </li>
        {law.ancestors.map((a) => (
          <li key={a.id}>
            <span aria-hidden="true" className="mr-2">
              ›
            </span>
            <Link href={`/statute/${a.id}`} className="link">
              {shortCitation(a.citation)}
              {a.heading && a.heading !== shortCitation(a.citation) && `: ${a.heading}`}
            </Link>
          </li>
        ))}
        <li aria-current="page">
          <span aria-hidden="true" className="mr-2">
              ›
            </span>
          {shortCitation(law.citation)}
        </li>
      </ol>
    </nav>
  );
}

/** Where the text came from, with the credit its license asks for. */
function TextSource({ source, hasLink }: { source: NonNullable<CurrentText["source"]>; hasLink: boolean }) {
  return (
    <section aria-labelledby="source-heading" className="break-words text-[15px] leading-[23px] lg:sticky lg:top-8">
      <h2 id="source-heading" className="text-[17px] font-semibold text-ink-900">
        Where this text comes from
      </h2>
      <p className="mt-2">
        <strong className="font-semibold text-ink-900">{source.name}</strong>, {source.publisher}.
      </p>
      <p className="mt-2">
        {source.isOfficial
          ? "This is an official source."
          : `This is not an official copy.${hasLink ? " Check it against the source linked above." : ""}`}
        {source.copiedOn && ` Copied ${formatDate(source.copiedOn)}.`}
      </p>
      {source.currencyNote && <p className="mt-2">The publisher&apos;s note on dates: {source.currencyNote}</p>}
      {source.attribution && <p className="mt-2">Credit: <Credit text={source.attribution} /></p>}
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
    <section aria-labelledby="related-heading" className="py-8">
      <h2 id="related-heading" className="title-section">
        Related laws
      </h2>
      {groups.map((group) => (
        <div key={group.label}>
          <h3 className="mt-5 text-[17px] font-semibold text-ink-900">{group.label}</h3>
          <LawList laws={group.laws} />
        </div>
      ))}
    </section>
  );
}

function Versions({ lawId, shownId, versions }: { lawId: string; shownId?: string; versions: LawVersion[] }) {
  if (versions.length < 2) return null;
  return (
    <section aria-labelledby="versions-heading" className="py-8">
      <h2 id="versions-heading" className="title-section">
        Versions we have
      </h2>
      <ul className="mt-3 space-y-2">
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
                <Link href={`/statute/${lawId}?version=${v.id}`} className="link">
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
