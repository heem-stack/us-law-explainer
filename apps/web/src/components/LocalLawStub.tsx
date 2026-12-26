import { ExternalLink } from "./ExternalLink";

const HOSTS = [
  { name: "Municode Library", url: "https://library.municode.com/", note: "Choose the state, then the county or city." },
  {
    name: "American Legal Publishing Code Library",
    url: "https://codelibrary.amlegal.com/",
    note: "Try this one if your city or county is not on Municode.",
  },
];

/**
 * We hold no county or city law (docs/mvp-tech-spec.md §1.2, §9: no source
 * covers them all), so this says so and points to where they are published.
 */
export function LocalLawStub({ query }: { query?: string }) {
  return (
    <div className="max-w-3xl">
      <h1 className="title-page">County and city law</h1>
      <p className="mt-3 text-[18px] leading-[28px]">
        {query && (
          <>
            Your search for <strong>&ldquo;{query}&rdquo;</strong> looks like it is about a county or city.{" "}
          </>
        )}
        We only have federal and state law. Most counties and cities publish their laws on one of these two sites.
      </p>
      <ul className="mt-6 divide-y divide-border-subtle border-y border-border-subtle">
        {HOSTS.map(({ name, url, note }) => (
          <li key={url} className="py-4 text-[18px] leading-[28px]">
            <ExternalLink href={url}>{name}</ExternalLink>
            <span className="block text-[16px] leading-[24px]">{note}</span>
          </li>
        ))}
      </ul>
      <p className="mt-6">
        We don&apos;t run these sites or check what is on them. If you can&apos;t find a law there, ask the county or
        city clerk&apos;s office.
      </p>
    </div>
  );
}
