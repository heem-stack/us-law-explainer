import { LocalLawStub } from "@/components/LocalLawStub";

export const metadata = {
  title: "County & city law | US Law Explainer",
};

export default function LocalLawPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <h1 className="text-2xl font-bold text-slate-900">County &amp; city law</h1>
      <p className="mt-2 text-slate-700">
        This platform covers federal and state law. Here&apos;s where to look for law at the county or
        city level.
      </p>
      <div className="mt-6">
        <LocalLawStub />
      </div>
    </div>
  );
}
