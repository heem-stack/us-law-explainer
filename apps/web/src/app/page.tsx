import { SearchBar } from "@/components/SearchBar";
import { JurisdictionPicker } from "@/components/JurisdictionPicker";
import { TopicList } from "@/components/TopicList";

export default function HomePage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <section aria-labelledby="hero-heading" className="mb-10">
        <h1 id="hero-heading" className="text-3xl font-extrabold text-slate-900 sm:text-4xl">
          Know your rights, in plain English
        </h1>
        <p className="mt-3 max-w-2xl text-lg text-slate-700">
          Look up federal and state law, see whether it&apos;s still in force, and see
          cited, sourced data on who it affects — written so anyone can understand it.
        </p>
        <div className="mt-6 max-w-2xl">
          <SearchBar />
        </div>
      </section>

      <section className="mb-10 border-t border-slate-200 pt-8">
        <JurisdictionPicker />
      </section>

      <section className="border-t border-slate-200 pt-8">
        <TopicList />
      </section>
    </div>
  );
}
