import Link from "next/link";
import type { Topic } from "@/lib/api/types";
import { Section } from "./Section";

/** Each opens a search for laws that use the topic's words; the words are in
 * apps/api/app/services/topics.py. */
const TOPICS: { topic: Topic; label: string; description: string }[] = [
  { topic: "voting", label: "Voting", description: "Voters, ballots, polling places and elections." },
  { topic: "school", label: "School", description: "Schools, students, teachers and public education." },
  { topic: "work", label: "Work", description: "Employers, employees, wages and overtime." },
  { topic: "family", label: "Family", description: "Marriage, divorce, children and parents." },
  { topic: "police", label: "Police", description: "Police officers, arrests and search warrants." },
];

export function TopicList() {
  return (
    <Section id="topics" title="Browse by topic">
      <ul className="divide-y divide-border-subtle border-t border-border-subtle lg:-mt-4 lg:border-t-0">
        {TOPICS.map(({ topic, label, description }) => (
          <li key={topic}>
            <Link
              href={`/search?topic=${topic}`}
              className="group flex min-h-14 flex-col justify-center gap-x-6 py-3 hover:bg-surface-1 sm:flex-row sm:items-baseline sm:justify-start"
            >
              <span className="link text-[18px] font-semibold sm:w-32 sm:shrink-0">{label}</span>
              <span className="flex-1">{description}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Section>
  );
}
