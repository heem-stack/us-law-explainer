import { ExternalLink } from "./ExternalLink";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-border-subtle bg-surface-0">
      <div className="mx-auto max-w-5xl px-4 py-6 text-[14px] text-ink-700 sm:px-6">
        <p>
          US Law Explainer provides legal <strong>information</strong>, not legal advice. It doesn&apos;t know your
          specific situation and can&apos;t tell you what to do.
        </p>
        <p className="mt-2">
          Need help with a legal problem? Find free or low-cost help at{" "}
          <ExternalLink href="https://www.usa.gov/legal-aid">USA.gov legal aid</ExternalLink> or{" "}
          <ExternalLink href="https://www.lawhelp.org/">LawHelp.org</ExternalLink>.
        </p>
      </div>
    </footer>
  );
}
