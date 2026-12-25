import Link from "next/link";
import type { Topic } from "@/lib/api/types";

/** Each opens a search for laws that use the topic's words; the words are in
 * apps/api/app/services/topics.py. */
const CARDS: { topic: Topic; label: string; description: string }[] = [
  { topic: "voting", label: "Voting", description: "Laws about voters, ballots, polling places and elections." },
  { topic: "school", label: "School", description: "Laws about schools, students, teachers and public education." },
  { topic: "work", label: "Work", description: "Laws about employers, employees, wages and overtime." },
  { topic: "family", label: "Family", description: "Laws about marriage, divorce, children and parents." },
  { topic: "police", label: "Police", description: "Laws about police officers, arrests and search warrants." },
];

export function TopicList() {
  return (
    <div>
      <h2 className="text-[24px] font-bold leading-[32px] text-ink-900">Browse by Topic</h2>
      <ul className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3">
        {CARDS.map(({ topic, label, description }) => (
          <li key={topic}>
            <Link
              href={`/search?topic=${topic}`}
              className="group block h-full rounded-md border border-border-subtle bg-surface-0 p-4 shadow-[0_4px_12px_rgba(20,33,61,0.06)] hover:bg-accent-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
            >
              <span className="block text-[20px] font-semibold leading-[28px] text-accent-600 group-hover:underline">{label}</span>
              <span className="mt-1 block text-[14px] text-ink-700">{description}</span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
