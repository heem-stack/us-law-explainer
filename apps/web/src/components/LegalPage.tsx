import { formatDate } from "@/lib/format";
import { CONTACT_EMAIL, LEGAL_UPDATED } from "@/lib/site";

/** The layout shared by the terms, privacy, accessibility, contact and credits pages. */
export function LegalPage({ title, intro, children }: { title: string; intro: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="wrap pt-10 sm:pt-14">
      <article className="max-w-[68ch] text-[17px] leading-[28px]">
        <h1 className="title-page">{title}</h1>
        <p className="mt-2 text-[15px] text-ink-500">Last updated {formatDate(LEGAL_UPDATED)}</p>
        <div className="mt-5 text-[19px] leading-[30px] text-ink-900">{intro}</div>
        {children}
      </article>
    </div>
  );
}

export function Part({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="mt-9 space-y-3">
      <h2 id={id} className="title-section scroll-mt-6">
        {title}
      </h2>
      {children}
    </section>
  );
}

export function Bullets({ children }: { children: React.ReactNode }) {
  return <ul className="list-disc space-y-2 pl-6">{children}</ul>;
}

export function ContactLink() {
  return (
    <a href={`mailto:${CONTACT_EMAIL}`} className="link break-words">
      {CONTACT_EMAIL}
    </a>
  );
}
