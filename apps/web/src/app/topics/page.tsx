import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Section } from "@/components/Section";
import { apiClient } from "@/lib/api/client";
import { pageMetadata } from "@/lib/seo";

export const metadata: Metadata = pageMetadata({
  title: "Laws by topic",
  description:
    "Pick a topic, like security deposits, overtime, child custody or speeding, and read the main law on it in each state. Free.",
  path: "/topics",
});

export default async function TopicsPage() {
  await connection();
  const groups = await apiClient.getTopics();
  return (
    <div className="wrap pt-10 sm:pt-14">
      <h1 className="title-page">Laws by topic</h1>
      <p className="mt-3 max-w-[65ch] text-[18px] leading-[28px]">
        Pick a topic to see the main law on it in each state. If yours isn&apos;t here,{" "}
        <Link href="/search" className="link">
          search for it
        </Link>
        .
      </p>
      <div className="mt-4 divide-y divide-border-subtle">
        {groups.map(({ title, topics }) => (
          <Section key={title} id={title.toLowerCase().replace(/[^a-z]+/g, "-")} title={title}>
            <ul className="gap-x-8 sm:columns-2 xl:columns-3">
              {topics.map((topic) => (
                <li key={topic.slug} className="break-inside-avoid">
                  <Link href={`/topics/${topic.slug}`} className="link flex min-h-10 items-center py-1">
                    {topic.title}
                  </Link>
                </li>
              ))}
            </ul>
          </Section>
        ))}
      </div>
    </div>
  );
}
