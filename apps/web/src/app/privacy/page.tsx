import type { Metadata } from "next";
import { ExternalLink } from "@/components/ExternalLink";
import { Bullets, ContactLink, LegalPage, Part } from "@/components/LegalPage";
import { OWNER } from "@/lib/site";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Privacy notice",
  description:
    "What US Law Explainer collects when you read or search the site, who handles it, and the choices you have.",
  path: "/privacy",
});

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Privacy notice"
      intro={
        <p>
          {OWNER} runs this site. You don&apos;t need an account, and we don&apos;t ask for your name. We show no ads and we don&apos;t sell or
          rent information about you.
        </p>
      }
    >
      <Part id="collected" title="What is collected when you visit">
        <Bullets>
          <li>
            <strong>Technical records.</strong> The companies that run our servers record each request to keep the site
            working and safe. A record can include your internet (IP) address, your browser type, the time and the
            address of the page.
          </li>
          <li>
            <strong>Words you search for.</strong> We use them to find laws. They are part of the results page&apos;s
            address, so they can appear in those technical records and in your own browser&apos;s history. Please
            don&apos;t type names, case numbers or other private details into the search box.
          </li>
          <li>
            <strong>Visit counts.</strong> We may use Cloudflare Web Analytics to count visits. It measures things such as
            the page visited, the site that linked to it and how fast it loaded. Cloudflare says that it uses no cookies
            for this and does not store your IP address.
          </li>
          <li>
            <strong>Email.</strong> If you write to us, we get your address and what you wrote. We use them to answer you
            and to fix what you reported.
          </li>
        </Bullets>
      </Part>

      <Part id="cookies" title="Cookies and tracking">
        <p>
          We don&apos;t set cookies, and we don&apos;t track you across other websites. Cloudflare may set a cookie that
          it needs to protect the site from attacks.
        </p>
        <p>
          Because we don&apos;t track you across websites, the site works the same way whether or not your browser sends
          a &ldquo;Do Not Track&rdquo; or Global Privacy Control signal. We don&apos;t let advertisers or data brokers
          collect information about you here.
        </p>
        <p>
          The Listen button uses a voice supplied by your browser or device. Some browsers send the text of the summary to
          their maker to create the voice.
        </p>
      </Part>

      <Part id="shared" title="Who can see it">
        <p>These companies handle information for us so that the site can run:</p>
        <Bullets>
          <li>
            Cloudflare delivers the site, protects it and counts visits. Read{" "}
            <ExternalLink href="https://www.cloudflare.com/privacypolicy/">Cloudflare&apos;s privacy policy</ExternalLink>.
          </li>
          <li>
            Railway runs our search server, and Neon runs the database of laws. Your search words pass through both. Read{" "}
            <ExternalLink href="https://railway.com/legal/privacy">Railway&apos;s</ExternalLink> and{" "}
            <ExternalLink href="https://neon.com/privacy-policy">Neon&apos;s</ExternalLink> privacy policies.
          </li>
        </Bullets>
        <p>
          We may also share information if the law requires it, such as under a court order, or to stop an attack on the
          site.
        </p>
      </Part>

      <Part id="kept" title="How long it is kept">
        <p>
          We keep no list of who searched for what. The companies above delete their technical records on their own
          schedules. We keep emails only as long as we need them to deal with what you wrote about, or as the law
          requires.
        </p>
      </Part>

      <Part id="choices" title="Your choices">
        <p>
          You can ask what information we have about you, or ask us to correct or delete it, by writing to{" "}
          <ContactLink />. We will answer wherever you live. We may need to ask a question to be sure that the
          information is yours. We usually can&apos;t link technical records to a person.
        </p>
      </Part>

      <Part id="children" title="Children">
        <p>
          The site is for a general audience. We don&apos;t knowingly collect personal information from children under 13.
          If you think a child has sent us some, tell us and we will delete it.
        </p>
      </Part>

      <Part id="changes" title="Where data is handled, and changes">
        <p>
          The site is run from the United States and is meant for people reading U.S. law. If we change this notice, we
          will post the new one here and change the date at the top. We won&apos;t use information we already have in a
          new way without telling the people it is about, if we can reach them.
        </p>
      </Part>
    </LegalPage>
  );
}
