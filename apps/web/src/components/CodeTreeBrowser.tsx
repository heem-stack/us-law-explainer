import Link from "next/link";
import type { CodeTreeNode } from "@/lib/api/types";

/**
 * Renders a jurisdiction's code tree (title/chapter/section) for browsing
 * with no search text -- e.g. clicking a state on the home page. This is
 * the real shape `GET /jurisdiction/:id/code` returns (docs/mvp-tech-
 * spec.md §8): a hierarchy, not ranked search hits, since there's no
 * query to rank against. A leaf (no children) links straight to its
 * statute detail page; a branch node just lists its children nested,
 * keeping legal citation structure visible per docs/design-system.md §1
 * ("Structure over cleverness... kept, not simplified away").
 */
export function CodeTreeBrowser({ nodes }: { nodes: CodeTreeNode[] }) {
  if (nodes.length === 0) {
    return (
      <p className="mt-4 text-ink-700">
        No statutes are in our database for this jurisdiction yet. Try{" "}
        <Link href="/" className="font-medium text-accent-600 underline underline-offset-2">
          another jurisdiction or a topic
        </Link>
        .
      </p>
    );
  }

  return (
    <ul className="mt-4 space-y-2">
      {nodes.map((node) => (
        <CodeTreeNodeItem key={node.id} node={node} />
      ))}
    </ul>
  );
}

function CodeTreeNodeItem({ node }: { node: CodeTreeNode }) {
  const isLeaf = node.children.length === 0;

  if (isLeaf) {
    return (
      <li>
        <Link
          href={`/statute/${node.id}`}
          className="flex flex-col rounded-md border border-border-subtle bg-surface-0 p-4 shadow-[0_4px_12px_rgba(20,33,61,0.06)] hover:border-border-strong"
        >
          <span className="font-serif text-[14px] font-medium text-ink-500">{node.citation}</span>
          <span className="mt-1 text-[16px] font-semibold text-ink-900">{node.heading}</span>
        </Link>
      </li>
    );
  }

  return (
    <li className="rounded-md border border-border-subtle bg-surface-0 p-4">
      <p className="font-serif text-[14px] font-medium text-ink-500">{node.citation}</p>
      <p className="mt-1 text-[16px] font-semibold text-ink-900">{node.heading}</p>
      <ul className="mt-3 space-y-2 border-l border-border-subtle pl-4">
        {node.children.map((child) => (
          <CodeTreeNodeItem key={child.id} node={child} />
        ))}
      </ul>
    </li>
  );
}
