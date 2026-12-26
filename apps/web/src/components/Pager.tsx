import Link from "next/link";
import { href } from "@/lib/params";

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
    <nav aria-label="Pages" className="mt-6 flex flex-wrap items-center gap-4">
      {page > 1 && (
        <Link className="btn-secondary" href={href(path, { ...params, page: page === 2 ? undefined : page - 1 })}>
          Previous page
        </Link>
      )}
      <span>Page {page}</span>
      {hasMore && (
        <Link className="btn-secondary" href={href(path, { ...params, page: page + 1 })}>
          Next page
        </Link>
      )}
    </nav>
  );
}
