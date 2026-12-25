import type { Metadata } from "next";
import { ExternalLink } from "@/components/ExternalLink";
import { Bullets, ContactLink, LegalPage, Part } from "@/components/LegalPage";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Accessibility",
  description:
    "How US Law Explainer works with assistive technology, and how to tell us about a page you have trouble using.",
  path: "/accessibility",
});

export default function AccessibilityPage() {
  return (
    <LegalPage
      title="Accessibility"
      intro={<p>We want everyone to be able to read the law here, including people who use assistive technology.</p>}
    >
      <Part id="aim" title="What we aim for">
        <p>
          We design the site to meet the{" "}
          <ExternalLink href="https://www.w3.org/TR/WCAG22/">Web Content Accessibility Guidelines 2.2</ExternalLink>, level
          AA. We check it ourselves. No outside expert has audited it, so we may have missed something.
        </p>
      </Part>
      <Part id="limits" title="Where you may have trouble">
        <Bullets>
          <li>The text of a law is copied as its source published it. Tables and long lists can be hard to follow.</li>
          <li>The Listen button works only if your browser supplies a voice, and only for laws that have a summary.</li>
          <li>Other websites we link to may not be accessible.</li>
        </Bullets>
      </Part>
      <Part id="tell-us" title="Tell us about a problem">
        <p>
          Write to <ContactLink />. Tell us the address of the page and what went wrong. If you can&apos;t read
          something here, ask us for it in another form, such as plain text by email, at no cost.
        </p>
      </Part>
    </LegalPage>
  );
}
