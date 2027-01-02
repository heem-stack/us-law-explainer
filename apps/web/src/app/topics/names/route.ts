import { connection } from "next/server";
import { apiClient } from "@/lib/api/client";

/** The topic names, for the search box (TopicSuggestions.tsx). */
export async function GET() {
  await connection();
  const groups = await apiClient.getTopics();
  const names = groups.flatMap((group) => group.topics.map((topic) => topic.title));
  return Response.json([...new Set(names)].sort(), {
    headers: { "Cache-Control": "public, max-age=86400", "X-Robots-Tag": "noindex" },
  });
}
