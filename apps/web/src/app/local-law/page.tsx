import { LocalLawStub } from "@/components/LocalLawStub";

export const metadata = {
  title: "County and city law | US Law Explainer",
};

export default function LocalLawPage() {
  return (
    <div className="wrap pt-10 sm:pt-14">
      <LocalLawStub />
    </div>
  );
}
