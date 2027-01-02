import { expect, test, type Page } from "@playwright/test";

const heading = (page: Page, name: string | RegExp) => page.getByRole("heading", { name });

async function openLaw(page: Page, citation: string) {
  await page.goto(`/search?q=${encodeURIComponent(citation)}`);
  await page.getByRole("main").getByRole("link").filter({ has: page.getByText(citation, { exact: true }) }).click();
  await expect(heading(page, "Text of the law")).toBeVisible();
}

test("a topic opens laws that use its words, and can be narrowed to one state", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: /^School/ }).click();
  await expect(heading(page, "Laws about school")).toBeVisible();
  await page.getByLabel("Show laws from").selectOption({ label: "California" });
  await page.getByRole("button", { name: "Show" }).click();
  await expect(heading(page, "Laws about school in California law")).toBeVisible();
  await expect(page.getByRole("main").getByText("· California ·").first()).toBeVisible();
  await expect(page.getByRole("main").getByText("· United States ·")).toHaveCount(0);
});

test("results have a second page", async ({ page }) => {
  await page.goto("/search?topic=school");
  const first = await page.getByRole("main").getByRole("heading", { level: 2 }).first().innerText();
  await page.getByRole("link", { name: "Next page" }).click();
  await expect(page.getByText("Page 2", { exact: true })).toBeVisible();
  await expect(page.getByRole("main").getByRole("heading", { level: 2 }).first()).not.toHaveText(first);
  await page.getByRole("link", { name: "Previous page" }).click();
  await expect(page.getByRole("main").getByRole("heading", { level: 2 }).first()).toHaveText(first);
});

test("browsing goes from a state down to one law, and back up", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "California", exact: true }).click();
  await page.getByRole("link", { name: /Cal\. Example Code/ }).click();
  await page.getByRole("link", { name: /School attendance/ }).click();
  await expect(heading(page, "What's Inside")).toBeVisible();
  await page.getByRole("link", { name: "Next page" }).click();
  await page.getByRole("link", { name: /Example section 120/ }).click();
  await expect(heading(page, "Text of the law")).toBeVisible();
  await page.getByRole("navigation", { name: "Where this law sits" }).getByRole("link", { name: /School attendance/ }).click();
  await expect(page.getByRole("link", { name: /Example section 1$/ })).toBeVisible();
});

test("a law without a summary still shows its own words", async ({ page }) => {
  await openLaw(page, "Cal. Example Code § 2");
  await expect(page.getByText("We don't have a plain-language summary")).toBeVisible();
  await expect(page.getByText("A student shall attend school").first()).toBeVisible();
  await expect(page.getByRole("button", { name: /read summary aloud/ })).toHaveCount(0);
});

test("a search inside a state stays in that state", async ({ page }) => {
  await page.goto("/search?jurisdiction=tx");
  await page.getByLabel("Search Texas law").fill("school");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(heading(page, /in Texas law/)).toBeVisible();
  await expect(page.getByText("· California ·")).toHaveCount(0);
});

test("a state we don't have says so and points to its own site", async ({ page }) => {
  await page.goto("/search?q=school&jurisdiction=oh");
  await expect(page.getByText("We don't have Ohio law yet")).toBeVisible();
  await expect(page.getByRole("link", { name: /where Ohio publishes/ })).toHaveAttribute("href", /codes\.ohio\.gov/);
});

test("a struck-down law says so in the list, the badge and the rulings", async ({ page }) => {
  await page.goto("/search?q=Cal.+Penal+Code+§+286.5");
  await expect(page.getByText(/Struck down by a court/).first()).toBeVisible();
  await page.getByRole("main").getByRole("link").filter({ hasText: "286.5" }).first().click();
  await page.getByRole("link", { name: /Illustrative Court Ruling.*data\) \(2003\)/ }).click();
  await expect(heading(page, "Court Rulings")).toBeInViewport();
  await expect(page.getByText("September 1, 2003")).toBeVisible();
  await expect(page.getByText("The state cannot enforce this law.")).toBeVisible();
});

test("an earlier version can be read, and its ruling is explained", async ({ page }) => {
  await openLaw(page, "Cal. Example Code § 1");
  await expect(page.getByText("This ruling was about a different version of this law")).toBeVisible();
  await page.getByRole("link", { name: "January 1, 2001 to July 1, 2020" }).click();
  await expect(page.getByText("The earlier wording of rule 1.")).toBeVisible();
  await page.getByRole("link", { name: "Go to the current version" }).click();
  await expect(page.getByText("The earlier wording of rule 1.")).toHaveCount(0);
  await expect(page.getByText("Rule 1.").first()).toBeVisible();
});

test("a list in a summary is a real list", async ({ page }) => {
  await openLaw(page, "42 U.S.C. § 1983");
  const summary = page.getByRole("region", { name: "Plain-language summary" });
  await expect(summary.getByRole("listitem").filter({ hasText: /^a police officer; or$/ })).toBeVisible();
  await expect(summary.getByRole("listitem").getByRole("listitem")).toHaveText(["a jail guard; or", "a school official."]);
  await expect(summary).not.toContainText("- a");
});

test("related laws link to each other", async ({ page }) => {
  await openLaw(page, "18 U.S.C. § 1001");
  await page.getByRole("link", { name: /42 U\.S\.C\. § 1983/ }).click();
  await expect(heading(page, "Laws that mention this one")).toBeVisible();
});

test("read aloud pauses, resumes at the same sentence, and stops", async ({ page }) => {
  // Test browsers have no voices, so record what would have been spoken.
  await page.addInitScript(() => {
    const spoken: string[] = [];
    let current: SpeechSynthesisUtterance | null = null;
    Object.assign(window, {
      spoken,
      finishSentence: () => current?.onend?.(new Event("end") as SpeechSynthesisEvent),
    });
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        speak: (u: SpeechSynthesisUtterance) => {
          current = u;
          spoken.push(u.text.trim());
        },
        cancel: () => {},
      },
    });
  });
  const spoken = () => page.evaluate(() => (window as unknown as { spoken: string[] }).spoken);
  const finishSentence = () => page.evaluate(() => (window as unknown as { finishSentence(): void }).finishSentence());

  await openLaw(page, "18 U.S.C. § 1001");
  await page.getByRole("button", { name: /^Listen/ }).click();
  await finishSentence();
  await page.getByRole("button", { name: /^Pause/ }).click();
  await finishSentence(); // a late event after the pause must change nothing
  await page.getByRole("button", { name: /^Resume/ }).click();
  const [first, second, third, ...rest] = await spoken();
  expect(first).toMatch(/^It is a federal crime/);
  expect(second).toMatch(/^This can lead to/);
  expect(third).toBe(second);
  expect(rest).toEqual([]);
  await page.getByRole("button", { name: "Stop" }).click();
  await expect(page.getByRole("button", { name: /^Listen/ })).toBeVisible();
});

test("copying a citation says whether it worked", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await openLaw(page, "18 U.S.C. § 1001");
  await page.getByRole("button", { name: "Copy citation and link" }).click();
  await expect(page.getByText("Copied.")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("18 U.S.C. § 1001, http");
});

test("on a phone, long text under a summary unfolds", async ({ page, isMobile }) => {
  test.skip(!isMobile, "the text is always open on wide screens");
  await openLaw(page, "18 U.S.C. § 1001");
  const text = page.locator("#statute-text");
  const folded = (await text.boundingBox())!.height;
  const button = page.getByRole("button", { name: "View the full text of the law" });
  if (await button.isVisible()) {
    await button.click();
    await expect(page.getByRole("button", { name: "Show less" })).toBeVisible();
    expect((await text.boundingBox())!.height).toBeGreaterThan(folded);
  }
});

test("no page scrolls sideways", async ({ page }) => {
  for (const path of ["/", "/topics", "/topics/overtime", "/search?topic=school", "/search?jurisdiction=ca", "/local-law", "/coverage", "/terms", "/privacy", "/credits"]) {
    await page.goto(path);
    await expect(page.getByRole("main").getByRole("heading").first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(0);
  }
});

test("an address that isn't a law gets the not-found page", async ({ page }) => {
  for (const path of ["/statute/nonsense", "/statute/00000000-0000-4000-8000-000000000000", "/nope"]) {
    await page.goto(path);
    await expect(heading(page, /couldn't find that page/)).toBeVisible();
  }
});

test("a law says where its text came from, and only calls a real date the day it took effect", async ({ page }) => {
  await openLaw(page, "Cal. Example Code § 2");
  await expect(page.getByText("Text as of July 1, 2020")).toBeVisible();
  await expect(page.getByText(/In effect since/)).toHaveCount(0);
  await expect(page.getByText("This is not an official copy")).toBeVisible();
  await expect(page.getByText(/^Credit: Example Code/)).toBeVisible();
  await openLaw(page, "Cal. Example Code § 1");
  await expect(page.getByText("In effect since July 1, 2020")).toBeVisible();
});

test("search results carry the credit for their text", async ({ page }) => {
  await page.goto("/search?topic=school");
  await expect(heading(page, "Credit for the texts above")).toBeVisible();
  await expect(page.getByText("Example Code, made-up edition, by Example Publisher (CC BY 4.0).")).toHaveCount(1);
});

test("the coverage page says what we have and what we lack", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "See what we have" }).click();
  await expect(heading(page, "What we have, and what we don't")).toBeVisible();
  await expect(page.getByText("379 made-up sections are missing.")).toBeVisible();
  const ohio = page.getByRole("listitem").filter({ has: heading(page, "Ohio") });
  await expect(ohio.getByText("Not yet")).toBeVisible();
  await expect(ohio.getByRole("link", { name: "Read it on the official site" })).toHaveAttribute("href", /codes\.ohio\.gov/);
  await page.getByRole("link", { name: "Browse California law" }).click();
  await expect(heading(page, "Browsing California law")).toBeVisible();
});

test("every page links to the terms and the privacy notice, and says it is not advice", async ({ page }) => {
  for (const path of ["/", "/search?topic=school", "/terms", "/nope"]) {
    await page.goto(path);
    const footer = page.getByRole("contentinfo");
    await expect(footer.getByRole("link", { name: "Terms of use" })).toBeVisible();
    await expect(footer.getByRole("link", { name: "Privacy notice" })).toBeVisible();
    await expect(footer.getByText(/not legal advice/)).toBeVisible();
  }
  await page.getByRole("contentinfo").getByRole("link", { name: "Terms of use" }).click();
  await expect(heading(page, "Information, not legal advice")).toBeVisible();
});

test("the search box points to the terms before you search", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("search").getByText(/not legal advice/)).toBeVisible();
  await page.getByRole("search").getByRole("link", { name: "terms of use" }).click();
  await expect(page).toHaveURL(/\/terms$/);
});

test("a law with no recorded ruling is never called active", async ({ page }) => {
  await openLaw(page, "Cal. Example Code § 2");
  await expect(page.getByText("On the books, court rulings not checked")).toBeVisible();
  await expect(page.getByText("Active", { exact: true })).toHaveCount(0);
});

test("a credit links to its license", async ({ page }) => {
  for (const path of ["/search?topic=school", "/credits"]) {
    await page.goto(path);
    await expect(page.getByRole("link", { name: "CC BY 4.0" }).first()).toHaveAttribute("href", /creativecommons\.org\/licenses\/by\/4\.0/);
  }
});

test("reading the site sets no cookies, as the privacy notice says", async ({ page, context }) => {
  for (const path of ["/", "/search?q=school", "/privacy"]) await page.goto(path);
  expect(await context.cookies()).toEqual([]);
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
});

test("a search that names a state says it only looked there", async ({ page }) => {
  await page.goto("/search?q=school+in+California");
  await expect(page.getByText("so we searched California law only")).toBeVisible();
  await page.goto("/search?q=school+in+California&jurisdiction=tx");
  await page.getByRole("link", { name: "Search California law instead" }).click();
  await expect(heading(page, /in California law/)).toBeVisible();
  await expect(page.getByRole("main").getByText("· California ·").first()).toBeVisible();
});

test("a typing slip is mended, and the page says so", async ({ page }) => {
  await page.goto("/search?q=scool+attendance");
  await expect(page.getByText("We searched for school attendance")).toBeVisible();
});

test("a search about a territory says we don't hold its laws", async ({ page }) => {
  await page.goto("/search?q=school+in+Guam");
  await expect(page.getByText("We don't have Guam's own laws yet")).toBeVisible();
});

test("a law about to change says when, and leads to its other wording", async ({ page }) => {
  await page.goto("/search?q=kite+permit");
  const hits = page.getByRole("main").getByRole("link", { name: /Changing Code § 5/ });
  await expect(hits.first()).toContainText("current rule");
  await expect(page.getByRole("main")).toContainText("Not in effect until");
  await hits.first().click();
  await expect(page.getByText(/This law says it ends on .+ unless lawmakers change that date/)).toBeVisible();
  await page.getByRole("link", { name: "Kite permits, later rule" }).click();
  await expect(page.getByText(/This law is not in effect yet\. It says it starts on/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Kite permits, current rule" })).toBeVisible();
});

test("the topic list leads to the main law on a topic in each state", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "All topics" }).click();
  await page.getByRole("link", { name: "Overtime", exact: true }).click();
  await expect(heading(page, "Overtime")).toBeVisible();
  await expect(page.getByRole("link", { name: "Texas" })).toHaveAttribute("href", "/search?q=Overtime&jurisdiction=tx");
  await page.getByRole("link", { name: "Overtime pay (made up)" }).click();
  await expect(heading(page, "Text of the law")).toBeVisible();
  expect((await page.goto("/topics/nope"))?.status()).toBe(404);
});

test("the search box suggests topics once someone goes to it", async ({ page }) => {
  await page.goto("/");
  await page.locator("#search-input").focus();
  await expect(page.locator('#search-topics option[value="Security deposits"]')).toBeAttached();
});

test("reporting a mistake starts an email that names the page", async ({ page }) => {
  await openLaw(page, "18 U.S.C. § 1001");
  const mail = decodeURIComponent((await page.getByRole("link", { name: "Report a mistake" }).getAttribute("href"))!);
  expect(mail).toContain("Mistake on the page for 18 U.S.C. § 1001");
  expect(mail).toContain(`/statute/${page.url().split("/statute/")[1]}`);
});
