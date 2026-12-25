import { ExternalLink } from "./ExternalLink";

const LICENSES: Record<string, string> = { "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/" };
const LINKABLE = /(https?:\/\/[^\s)]+|CC BY 4\.0)/;

/** A source's credit line, with its addresses and its license as links. CC BY 4.0 §3(a)(1) asks for both. */
export function Credit({ text }: { text: string }) {
  return text.split(LINKABLE).map((part, i) =>
    LINKABLE.test(part) ? (
      <ExternalLink key={i} href={LICENSES[part] ?? part}>
        {part}
      </ExternalLink>
    ) : (
      part
    ),
  );
}
