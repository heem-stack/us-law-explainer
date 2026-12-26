import type { Metadata } from "next";
import Link from "next/link";
import { ExternalLink } from "@/components/ExternalLink";
import { Bullets, ContactLink, LegalPage, Part } from "@/components/LegalPage";
import { GOVERNING_STATE, OWNER } from "@/lib/site";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Terms of use",
  description:
    "The terms for using US Law Explainer: general information about the law, not legal advice, from an independent site that is not run by any government.",
  path: "/terms",
});

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of use"
      intro={
        <p>
          US Law Explainer gives general information about the law. <strong>It does not give legal advice.</strong> By
          using this site you agree to these terms. If you don&apos;t agree with them, please don&apos;t use the site.
        </p>
      }
    >
      <Part id="who" title="Who we are">
        <p>
          {OWNER} owns and runs US Law Explainer. In these terms, &ldquo;we&rdquo; means {OWNER} and the people who work
          on this site. We are independent. We are not a government agency, a court, a
          law firm or a lawyer referral service, and no government has approved this site.
        </p>
      </Part>

      <Part id="not-advice" title="Information, not legal advice">
        <Bullets>
          <li>Nothing here tells you what to do about your own situation.</li>
          <li>
            Using this site, or writing to us, does not make you our client. No lawyer-client relationship is created,
            and what you send us is not protected as a private talk with a lawyer.
          </li>
          <li>
            Legal problems often have short deadlines. Don&apos;t wait, and don&apos;t ignore advice from a lawyer,
            because of something you read here.
          </li>
        </Bullets>
        <p>
          For help with your own problem, talk to a lawyer licensed in your state.{" "}
          <ExternalLink href="https://www.usa.gov/legal-aid">USA.gov lists free and low-cost legal help</ExternalLink>.
        </p>
      </Part>

      <Part id="accuracy" title="What may be missing or wrong">
        <Bullets>
          <li>
            Our copies of laws can be incomplete, out of date or wrong. Many are not official copies. Each law&apos;s page
            says where its text came from.
          </li>
          <li>
            We do not have every law. <Link href="/coverage" className="link">See what we have and what we lack</Link>.
          </li>
          <li>
            We have not checked every law against court rulings. A law can still be on the books after a court has struck
            it down or limited it.
          </li>
          <li>Our search can miss laws that matter to you, and can show laws that don&apos;t apply to you.</li>
        </Bullets>
        <p>Before you rely on a law, read the official version and check that it is still in force.</p>
      </Part>

      <Part id="summaries" title="Plain-language summaries and findings">
        <p>
          A summary is a guide to a law, not the law. It leaves out details and exceptions. If a summary and the law
          disagree, the law is what counts.
        </p>
        <p>
          Some summaries start as a draft written by an artificial intelligence (AI) program. A person checks every
          summary before we publish it. That person may not be a lawyer.
        </p>
        <p>
          Findings about how a law is enforced come from the study named beside them. They describe the group that was
          studied. They don&apos;t say why a difference exists, and they don&apos;t accuse any person or agency of
          breaking the law.
        </p>
      </Part>

      <Part id="use" title="Using the site and its content">
        <p>
          The text of a law belongs to everyone. You may copy and share it. Some of the collections we use ask for
          credit, so <Link href="/credits" className="link">see the credits</Link> before you republish them.
        </p>
        <p>
          You may read, print, link to and share our own summaries and pages for personal, teaching or legal-help use if
          you name US Law Explainer. For any other use, please ask us first. Nothing here limits what copyright law or an
          open license already lets you do.
        </p>
        <p>Please don&apos;t:</p>
        <Bullets>
          <li>present this site or its summaries as official, or as advice from a lawyer;</li>
          <li>use the site to break the law or to harass or mislead someone;</li>
          <li>try to break into the site, or send it so many requests that others can&apos;t use it.</li>
        </Bullets>
      </Part>

      <Part id="links" title="Other websites">
        <p>
          We link to websites run by others. We don&apos;t control them, and a link does not mean that we endorse them or
          that they endorse us.
        </p>
      </Part>

      <Part id="no-warranty" title="No warranty">
        <p className="font-semibold text-ink-900">
          The site is free and is provided &ldquo;as is&rdquo; and &ldquo;as available.&rdquo; As far as the law allows,
          we make no warranties of any kind, express or implied. That includes any implied warranty of merchantability,
          fitness for a particular purpose, title or non-infringement, and any promise that the site is accurate,
          complete, current or always working.
        </p>
      </Part>

      <Part id="liability" title="Limits on what we are responsible for">
        <p className="font-semibold text-ink-900">
          As far as the law allows, we are not responsible for any loss or harm that comes from using this site, from
          relying on it, or from not being able to use it. That includes indirect, incidental, special and consequential
          losses, such as a missed deadline, lost money or a lost case.
        </p>
        <p>
          Some states do not allow these limits, so some of them may not apply to you. Nothing in these terms limits a
          right or a responsibility that the law does not let us limit.
        </p>
      </Part>

      <Part id="general" title="Changes and general terms">
        <p>
          We may change these terms. The date at the top shows when we last did. A change applies only from that date
          on. If a court finds that one part of these terms can&apos;t be enforced, the rest still applies.
        </p>
        <p>
          The laws of {GOVERNING_STATE} govern these terms, without regard to its conflict of laws rules. You keep any
          consumer protection that the law of your own state gives you and does not let you give up.
        </p>
        <p>
          Our <Link href="/privacy" className="link">privacy notice</Link> explains what happens to information about you.
          Questions? Write to <ContactLink />.
        </p>
      </Part>
    </LegalPage>
  );
}
