import Link from "next/link";
import { TOPICS, type Topic } from "@/lib/api/types";
import { Section } from "./Section";

/** Each opens a search for laws that use the topic's words; the words are in
 * apps/api/app/services/topics.py. */
export const TOPIC_DESCRIPTIONS: Record<Topic, string> = {
  voting: "Voters, ballots, polling places and elections.",
  school: "Schools, students, teachers and public education.",
  work: "Employers, employees, wages and overtime.",
  family: "Marriage, divorce, children and parents.",
  police: "Police officers, arrests and search warrants.",
};

export function TopicList() {
  return (
    <Section id="topics" title="Browse by topic">
      <ul className="divide-y divide-border-subtle border-t border-border-subtle lg:-mt-4 lg:border-t-0">
        {TOPICS.map((topic) => (
          <li key={topic}>
            <Link
              href={`/search?topic=${topic}`}
              className="group flex min-h-14 flex-col justify-center gap-x-6 py-3 hover:bg-surface-1 sm:flex-row sm:items-baseline sm:justify-start"
            >
              <span className="link text-[18px] font-semibold sm:w-32 sm:shrink-0">{topic[0].toUpperCase() + topic.slice(1)}</span>
              <span className="flex-1">{TOPIC_DESCRIPTIONS[topic]}</span>
            </Link>
          </li>
        ))}
      </ul>
      <p className="border-t border-border-subtle pt-4">
        <Link href="/topics" className="link text-[18px] font-semibold">
          All topics
        </Link>
        <span className="mt-1 block">Rent, pay, divorce, tickets and more, with the main law on each in every state we cover</span>
      </p>
    </Section>
  );
}
