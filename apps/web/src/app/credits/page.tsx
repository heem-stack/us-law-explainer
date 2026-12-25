import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Credit } from "@/components/Credit";
import { ExternalLink } from "@/components/ExternalLink";
import { Bullets, LegalPage, Part } from "@/components/LegalPage";
import { apiClient } from "@/lib/api/client";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Sources and credits",
  description:
    "Where the laws on US Law Explainer come from: the official sources, the open collections and their licenses.",
  path: "/credits",
});

export default async function CreditsPage() {
  await connection();
  const items = await apiClient.getCoverage();
  const credits = [...new Set(items.flatMap((i) => i.attribution ?? []))].sort();
  return (
    <LegalPage
      title="Sources and credits"
      intro={<p>We didn&apos;t write the laws on this site, and other people did much of the work of collecting them.</p>}
    >
      <Part id="official" title="Official sources">
        <Bullets>
          <li>
            U.S. Code: <ExternalLink href="https://uscode.house.gov/">Office of the Law Revision Counsel</ExternalLink>
          </li>
          <li>
            Code of Federal Regulations: <ExternalLink href="https://www.ecfr.gov/">eCFR</ExternalLink>
          </li>
          <li>
            U.S. Constitution: <ExternalLink href="https://www.govinfo.gov/">U.S. Government Publishing Office</ExternalLink>
          </li>
          <li>
            State constitutions: each state&apos;s own website, linked from{" "}
            <Link href="/coverage" className="link">
              what we have
            </Link>
          </li>
        </Bullets>
        <p>These offices do not run, sponsor or approve this site.</p>
      </Part>
      {credits.length > 0 && (
        <Part id="collections" title="Collections used under an open license">
          <p>
            We changed only the layout of these texts. Their publishers don&apos;t endorse this site, and supply them
            without a warranty.
          </p>
          <ul className="space-y-2 break-words text-[15px] leading-[23px]">
            {credits.map((credit) => (
              <li key={credit}>
                <Credit text={credit} />
              </li>
            ))}
          </ul>
        </Part>
      )}
      <Part id="software" title="Fonts and software">
        <p>
          The site uses the fonts{" "}
          <ExternalLink href="https://github.com/uswds/public-sans">Public Sans</ExternalLink> and{" "}
          <ExternalLink href="https://github.com/adobe-fonts/source-serif">Source Serif 4</ExternalLink>, both under the{" "}
          <ExternalLink href="https://openfontlicense.org/">SIL Open Font License</ExternalLink>. Search uses{" "}
          <ExternalLink href="https://huggingface.co/minishlab/potion-retrieval-32M">potion-retrieval-32M</ExternalLink> by
          The Minish Lab, under the MIT license.
        </p>
      </Part>
    </LegalPage>
  );
}
