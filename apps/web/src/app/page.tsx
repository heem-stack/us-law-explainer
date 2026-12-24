import { SearchBar } from "@/components/SearchBar";
import { JurisdictionPicker } from "@/components/JurisdictionPicker";
import { TopicList } from "@/components/TopicList";

export default function HomePage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <section aria-labelledby="hero-heading" className="mb-10">
        <h1 id="hero-heading" className="text-[32px] font-bold leading-[40px] text-ink-900">
          Know your rights, in plain English
        </h1>
        <p className="mt-3 max-w-2xl text-[16px] text-ink-700">
          Look up federal and state law, see whether it&apos;s still in force, and see
          cited, sourced data on who it affects — written so anyone can understand it.
        </p>
        <div className="mt-6 max-w-2xl">
          <SearchBar />
        </div>
      </section>

      <section className="mb-10 border-t border-border-subtle pt-8">
        <JurisdictionPicker />
      </section>

      <section className="border-t border-border-subtle pt-8">
        <TopicList />
      </section>
    </div>
  );
}
