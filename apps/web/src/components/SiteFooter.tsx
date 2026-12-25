import Link from "next/link";
import { ExternalLink } from "./ExternalLink";

const HEADING = "text-[16px] font-semibold text-ink-900";

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-border-subtle bg-surface-1 print:hidden">
      <div className="wrap grid gap-x-12 gap-y-8 py-10 text-[15px] leading-[24px] md:grid-cols-[2fr_1.5fr_1fr]">
        <section aria-labelledby="footer-about">
          <h2 id="footer-about" className={HEADING}>
            Before you rely on a law you read here
          </h2>
          <p className="mt-2 max-w-[56ch]">
            US Law Explainer gives legal <strong>information</strong>, not legal advice. It is independent and is
            not run by any government. Laws change, so check the source linked on each law&apos;s page.
          </p>
        </section>
        <section aria-labelledby="footer-help">
          <h2 id="footer-help" className={HEADING}>
            Get help with a legal problem
          </h2>
          <p className="mt-2">Find free or low-cost help near you:</p>
          <ul>
            <li className="py-1">
              <ExternalLink href="https://www.usa.gov/legal-aid">USA.gov legal aid</ExternalLink>
            </li>
            <li className="py-1">
              <ExternalLink href="https://www.lawhelp.org/">LawHelp.org</ExternalLink>
            </li>
          </ul>
        </section>
        <nav aria-labelledby="footer-site">
          <h2 id="footer-site" className={HEADING}>
            On this site
          </h2>
          <ul className="mt-1">
            {[
              ["/search", "Search the law"],
              ["/#places", "Browse by place"],
              ["/coverage", "What we have"],
              ["/local-law", "County and city law"],
            ].map(([href, label]) => (
              <li key={href} className="py-1">
                <Link href={href} className="link">
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </footer>
  );
}
