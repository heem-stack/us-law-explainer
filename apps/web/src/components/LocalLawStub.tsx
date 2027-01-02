import { ExternalLink } from "./ExternalLink";

const HOSTS = [
  { name: "Municode Library", url: "https://library.municode.com/", note: "Choose the state, then the county or city." },
  {
    name: "American Legal Publishing Code Library",
    url: "https://codelibrary.amlegal.com/",
    note: "Try this one if your city or county is not on Municode.",
  },
];

/** Large cities, and where each one's code is published (checked December 2026). */
const CITIES = [
  ["Austin", "https://library.municode.com/tx/austin/codes/code_of_ordinances"],
  ["Charlotte", "https://library.municode.com/nc/charlotte/codes/code_of_ordinances"],
  ["Chicago", "https://codelibrary.amlegal.com/codes/chicago/latest/"],
  ["Columbus, Ohio", "https://library.municode.com/oh/columbus/codes/code_of_ordinances"],
  ["Dallas", "https://codelibrary.amlegal.com/codes/dallas/latest/overview"],
  ["Fort Worth", "https://codelibrary.amlegal.com/codes/ftworth/latest/overview"],
  ["Houston", "https://www.houstontx.gov/codes/index.html"],
  ["Jacksonville", "https://library.municode.com/fl/jacksonville/codes/code_of_ordinances"],
  ["Los Angeles", "https://codelibrary.amlegal.com/codes/los_angeles/latest"],
  ["New York", "https://codelibrary.amlegal.com/codes/newyorkcity/latest/overview"],
  ["Philadelphia", "https://codelibrary.amlegal.com/codes/philadelphia/latest/overview"],
  ["Phoenix", "https://phoenix.municipal.codes/"],
  ["San Antonio", "https://library.municode.com/tx/san_antonio/codes/code_of_ordinances"],
  ["San Diego", "https://www.sandiego.gov/city-clerk/officialdocs/municipal-code"],
  ["San Jose", "https://library.municode.com/ca/san_jose/codes/code_of_ordinances"],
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
        We only have federal and state law. Counties and cities publish their own.
      </p>
      <h2 className="title-section mt-8">Large cities</h2>
      <ul className="mt-3 gap-x-8 sm:columns-2 md:columns-3">
        {CITIES.map(([name, url]) => (
          <li key={name} className="flex min-h-10 break-inside-avoid items-center py-1">
            <ExternalLink href={url}>{name}</ExternalLink>
          </li>
        ))}
      </ul>
      <h2 className="title-section mt-8">Everywhere else</h2>
      <p className="mt-3">Most counties and cities publish their laws on one of these two sites.</p>
      <ul className="mt-4 divide-y divide-border-subtle border-y border-border-subtle">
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
