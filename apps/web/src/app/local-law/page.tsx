import { LocalLawStub } from "@/components/LocalLawStub";
import { pageMetadata } from "@/lib/seo";

export const metadata = pageMetadata({
  title: "County and city law: where to find it",
  description:
    "How to find county and city ordinances: the two sites where most local governments publish their laws, and who to ask if yours isn't there.",
  path: "/local-law",
});

export default function LocalLawPage() {
  return (
    <div className="wrap pt-10 sm:pt-14">
      <LocalLawStub />
    </div>
  );
}
