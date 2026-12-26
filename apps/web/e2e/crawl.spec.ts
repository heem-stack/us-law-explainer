import { expect, test, type Page } from "@playwright/test";

/** One page of each kind, and the states that used to be dead ends. */
const PAGES = [
  "/",
  "/search",
  "/local-law",
  "/coverage",
  "/topics",
  "/topics/overtime",
  "/terms",
  "/privacy",
  "/accessibility",
  "/contact",
  "/credits",
  "/search?topic=school",
  "/search?q=school",
  "/search?q=county+school&jurisdiction=ca",
  "/search?q=zzznothing&jurisdiction=tx",
  "/search?jurisdiction=us",
  "/search?jurisdiction=ca",
  "/search?jurisdiction=oh",
  "/search?jurisdiction=pr",
  "/search?jurisdiction=springfield",
];

/** Waits for the page's own content, past any "Loading". */
async function settle(page: Page) {
  await expect(page.getByRole("main").getByRole("heading").first()).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Loading" })).toHaveCount(0);
}

const internalLinks = (page: Page) =>
  page.locator("a[href^='/']").evaluateAll((links) => [...new Set(links.map((a) => a.getAttribute("href")!))]);

test("every link on the site leads to a page with something on it", async ({ page }) => {
  test.setTimeout(120_000);
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`script error on ${page.url()}: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error") problems.push(`console error on ${page.url()}: ${m.text()}`);
  });

  const queue = [...PAGES];
  const seen = new Set(queue);
  // The 120 example sections are the same page 120 times over; three will do.
  let sampled = 0;
  let topics = 0;
  for (let path = queue.shift(); path; path = queue.shift()) {
    await page.goto(path);
    await settle(page);
    const heading = await page.getByRole("heading", { level: 1 }).or(page.getByRole("heading", { level: 2 })).first().innerText();
    if (/couldn.t find that page|went wrong/i.test(heading)) problems.push(`${path} is a dead end: ${heading}`);
    if (/^Example section/.test(heading) && ++sampled > 3) continue;
    for (const link of await internalLinks(page)) {
      if (!seen.has(link)) {
        seen.add(link);
        // So are the topics: the sitemap test opens each of them.
        if (link.startsWith("/topics/") && ++topics > 3) continue;
        if (sampled <= 3 || !link.startsWith("/statute/")) queue.push(link);
      }
    }
  }
  expect(problems).toEqual([]);
  expect(seen.size).toBeGreaterThan(60);
});

test("clicking each control on the home page goes somewhere", async ({ page }) => {
  await page.goto("/");
  await settle(page);
  // Until we know which states have laws, the page lists them all.
  await expect(page.getByRole("heading", { name: "States we don't have yet" })).toBeVisible();
  const links = await page.getByRole("main").locator("a[href^='/']").evaluateAll((all) => all.map((a) => a.getAttribute("href")!));
  expect(links.length).toBeGreaterThanOrEqual(9); // 5 topics, federal, 2 states, local law
  for (const link of links) {
    await page.goto("/");
    await page.getByRole("main").locator(`a[href="${link}"]`).click();
    await page.waitForURL((url) => url.pathname + url.search === link);
    await settle(page);
  }
});

test("every button does something or says why it can't", async ({ page }) => {
  for (const path of PAGES) {
    await page.goto(path);
    await settle(page);
    for (const button of await page.getByRole("button").all()) {
      await expect(button, `${path}: ${await button.innerText()}`).toBeEnabled();
      expect(await button.getAttribute("type"), path).toBe("submit"); // these pages only have form buttons
    }
  }
});

test("links that leave the site are real addresses and open safely", async ({ page }) => {
  for (const path of PAGES) {
    await page.goto(path);
    await settle(page);
    for (const link of await page.locator("a[target='_blank']").all()) {
      expect(await link.getAttribute("href"), path).toMatch(/^https?:\/\/[\w-]+\./);
      expect(await link.getAttribute("rel"), path).toContain("noopener");
    }
  }
});
