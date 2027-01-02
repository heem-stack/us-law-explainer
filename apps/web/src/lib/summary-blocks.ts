export interface ListItem {
  text: string;
  children: string[];
}

export type SummaryBlock = { kind: "text"; text: string } | { kind: "list"; items: ListItem[] };

const BULLET = /^(\s*)[-•]\s+(.*)$/;

/**
 * Splits a summary into paragraphs and bulleted lists. Summaries are plain text in
 * which a line that starts with "- " is a list item, indented when it belongs to the
 * item above. Labels such as "(a)" or "(1)" stay in the text: they are the law's own.
 */
export function summaryBlocks(summary: string): SummaryBlock[] {
  const blocks: SummaryBlock[] = [];
  let lines: string[] = [];
  let indent = 0;

  const endParagraph = () => {
    const text = lines.join("\n").trim();
    if (text) blocks.push({ kind: "text", text });
    lines = [];
  };

  for (const line of summary.split(/\r?\n/)) {
    const bullet = BULLET.exec(line);
    if (!bullet) {
      if (line.trim()) lines.push(line.trim());
      else endParagraph();
      continue;
    }
    endParagraph();
    const last = blocks.at(-1);
    if (last?.kind !== "list") {
      indent = bullet[1].length;
      blocks.push({ kind: "list", items: [{ text: bullet[2], children: [] }] });
    } else if (bullet[1].length > indent) {
      last.items[last.items.length - 1].children.push(bullet[2]);
    } else {
      last.items.push({ text: bullet[2], children: [] });
    }
  }
  endParagraph();
  return blocks;
}
