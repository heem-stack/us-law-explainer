import Link from "next/link";
import type { Topic } from "@/lib/api/types";

/** Illustrative example topics, per the MVP home-page spec. */
const TOPICS: { topic: Topic; label: string; description: string }[] = [
  { topic: "voting", label: "Voting", description: "Registering to vote, voter ID, and your rights at the polls." },
  { topic: "school", label: "School", description: "Attendance rules, student rights, and special education." },
  { topic: "work", label: "Work", description: "Minimum wage, overtime, leave, and workplace protections." },
  { topic: "family", label: "Family", description: "Marriage, parental leave, and family-related rights." },
  { topic: "police", label: "Police", description: "Searches, stops, arrests, and your rights with law enforcement." },
];

export function TopicList() {
  return (
    <div>
      <h2 className="text-xl font-bold text-slate-900">Browse by topic</h2>
      <ul className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3">
        {TOPICS.map(({ topic, label, description }) => (
          <li key={topic}>
            <Link
              href={`/search?topic=${topic}`}
              className="block h-full rounded-lg border border-slate-300 p-4 hover:border-blue-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
            >
              <span className="block text-lg font-semibold text-slate-900">{label}</span>
              <span className="mt-1 block text-sm text-slate-700">{description}</span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
