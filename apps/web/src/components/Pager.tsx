import Link from "next/link";
import { href } from "@/lib/params";

const LINK = "font-medium text-accent-600 underline underline-offset-2";

/** Previous and next links; nothing at all when there is only one page. */
export function Pager({
  path,
  params,
  page,
  hasMore,
}: {
  path: string;
  params?: Record<string, string | undefined>;
  page: number;
  hasMore: boolean;
}) {
  if (page === 1 && !hasMore) return null;
  return (
    <nav aria-label="Pages" className="mt-6 flex items-center gap-4 text-[14px] text-ink-700">
      {page > 1 && (
        <Link className={LINK} href={href(path, { ...params, page: page === 2 ? undefined : page - 1 })}>
          Previous page
        </Link>
      )}
      <span>Page {page}</span>
      {hasMore && (
        <Link className={LINK} href={href(path, { ...params, page: page + 1 })}>
          Next page
        </Link>
      )}
    </nav>
  );
}
