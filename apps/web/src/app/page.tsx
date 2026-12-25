import { JurisdictionPicker } from "@/components/JurisdictionPicker";
import { SearchBar } from "@/components/SearchBar";
import { TopicList } from "@/components/TopicList";

export default function HomePage() {
  return (
    <>
      <section aria-labelledby="hero-heading" className="on-navy border-t border-white/15 bg-ink-900">
        <div className="wrap pb-12 pt-10 sm:pb-16 sm:pt-14">
          <h1
            id="hero-heading"
            className="text-[32px] font-bold leading-[38px] tracking-[-0.015em] text-white sm:text-[44px] sm:leading-[52px]"
          >
            Find a law and read what it says
          </h1>
          <p className="mt-4 max-w-[60ch] text-[18px] leading-[28px] text-on-navy">
            Read the law&apos;s own words, see where they came from, and check whether a court has struck it down.
            Some laws also have a summary in plain English.
          </p>
          <div className="mt-8 max-w-3xl">
            <SearchBar onNavy />
          </div>
        </div>
      </section>
      <div className="wrap divide-y divide-border-subtle">
        <TopicList />
        <JurisdictionPicker />
      </div>
    </>
  );
}
