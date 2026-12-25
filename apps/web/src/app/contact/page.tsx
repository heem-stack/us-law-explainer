import type { Metadata } from "next";
import Link from "next/link";
import { ExternalLink } from "@/components/ExternalLink";
import { Bullets, ContactLink, LegalPage, Part } from "@/components/LegalPage";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Contact and corrections",
  description:
    "Report a mistake or a copyright problem on US Law Explainer, or find free and low-cost legal help.",
  path: "/contact",
});

export default function ContactPage() {
  return (
    <LegalPage
      title="Contact and corrections"
      intro={
        <p>
          Write to <ContactLink />. <strong>We can&apos;t give legal advice or take your case.</strong> Please don&apos;t
          send private facts about a legal problem.
        </p>
      }
    >
      <Part id="mistake" title="Report a mistake">
        <p>
          Tell us the address of the page, what is wrong and, if you can, where the right answer is published. We will
          check it against the source. If we were wrong, we will fix it or take it down.
        </p>
      </Part>
      <Part id="copyright" title="Report a copyright problem">
        <p>If you think something here uses your work without permission, send us:</p>
        <Bullets>
          <li>your name and how to reach you;</li>
          <li>the work you own;</li>
          <li>the address of the page here that uses it;</li>
          <li>a statement that you believe in good faith that the use is not allowed;</li>
          <li>
            a statement, under penalty of perjury, that what you sent is accurate and that you are the owner or may act
            for the owner;
          </li>
          <li>your signature, which can be your typed name.</li>
        </Bullets>
        <p>We will look into it and remove anything we should not be using. The text of a law itself has no copyright.</p>
      </Part>
      <Part id="other" title="Privacy and accessibility">
        <p>
          Use the same address. See our <Link href="/privacy" className="link">privacy notice</Link> and our{" "}
          <Link href="/accessibility" className="link">accessibility page</Link>.
        </p>
      </Part>
      <Part id="help" title="Help with a legal problem">
        <p>
          <ExternalLink href="https://www.usa.gov/legal-aid">USA.gov</ExternalLink> and{" "}
          <ExternalLink href="https://www.lawhelp.org/">LawHelp.org</ExternalLink> list free and low-cost legal help. In
          an emergency, call 911.
        </p>
      </Part>
    </LegalPage>
  );
}
