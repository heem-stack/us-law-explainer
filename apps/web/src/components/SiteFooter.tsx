import Link from "next/link";
import { OWNER } from "@/lib/site";
import { ExternalLink } from "./ExternalLink";

const HEADING = "text-[16px] font-semibold text-ink-900";

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-border-subtle bg-surface-1 print:hidden">
      <div className="wrap grid gap-x-12 gap-y-8 py-10 text-[15px] leading-[24px] sm:grid-cols-2 lg:grid-cols-[2fr_1.4fr_1fr_1fr]">
        <section aria-labelledby="footer-about">
          <h2 id="footer-about" className={HEADING}>
            Before you rely on a law you read here
          </h2>
          <p className="mt-2 max-w-[56ch]">
            US Law Explainer gives legal <strong>information</strong>, not legal advice. It is independent. It
            is not a law firm and is not run by any government. Laws change, so check the source linked on each law&apos;s page.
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
        <FooterLinks
          id="footer-site"
          title="On this site"
          links={[
            ["/search", "Search the law"],
            ["/#places", "Browse by place"],
            ["/coverage", "What we have"],
            ["/local-law", "County and city law"],
          ]}
        />
        <FooterLinks
          id="footer-policies"
          title="About and policies"
          links={[
            ["/terms", "Terms of use"],
            ["/privacy", "Privacy notice"],
            ["/accessibility", "Accessibility"],
            ["/contact", "Contact and corrections"],
            ["/credits", "Sources and credits"],
          ]}
        />
        <p className="text-ink-500 sm:col-span-2 lg:col-span-4">US Law Explainer is owned and run by {OWNER}.</p>
      </div>
    </footer>
  );
}

function FooterLinks({ id, title, links }: { id: string; title: string; links: [href: string, label: string][] }) {
  return (
    <nav aria-labelledby={id}>
      <h2 id={id} className={HEADING}>
        {title}
      </h2>
      <ul className="mt-1">
        {links.map(([href, label]) => (
          <li key={href} className="py-1">
            <Link href={href} className="link">
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
