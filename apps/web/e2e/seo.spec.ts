import { expect, test, type APIRequestContext } from "@playwright/test";

const SITE = "https://usalawexplained.com";

/** What a crawler that runs no scripts gets. */
async function read(request: APIRequestContext, path: string) {
  const res = await request.get(path);
  const html = await res.text();
  const head = html.slice(0, html.indexOf("</head>"));
  const tag = (pattern: RegExp) => head.match(pattern)?.[1];
  return {
    status: res.status(),
    title: tag(/<title>([^<]*)<\/title>/),
    description: tag(/<meta name="description" content="([^"]*)"/),
    canonical: tag(/<link rel="canonical" href="([^"]*)"/)?.replaceAll("&amp;", "&"),
    robots: tag(/<meta name="robots" content="([^"]*)"/),
    image: tag(/<meta property="og:image" content="([^"]*)"/),
    jsonLd: [...html.matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/g)].flatMap(
      (m) => JSON.parse(m[1])["@graph"] as Record<string, unknown>[],
    ),
  };
}

const locs = (xml: string) => [...xml.matchAll(/<loc>([^<]*)<\/loc>/g)].map((m) => m[1].replaceAll("&amp;", "&").replace(SITE, ""));

async function findLaw(request: APIRequestContext, citation: string): Promise<string> {
  const html = await (await request.get(`/search?q=${encodeURIComponent(citation)}`)).text();
  return html.match(/href="(\/statute\/[^"?]+)"/)![1];
}

test("every page in the sitemaps can be listed, under its own title and address", async ({ request }) => {
  const robots = await (await request.get("/robots.txt")).text();
  expect(robots).toContain(`Sitemap: ${SITE}/sitemap.xml`);
  expect(robots).not.toMatch(/Disallow: \S/);

  const maps = locs(await (await request.get("/sitemap.xml")).text());
  expect(maps).toContain("/sitemaps/ca.xml");
  expect(maps).not.toContain("/sitemaps/oh.xml"); // nothing loaded
  const paths = (await Promise.all(maps.map(async (m) => locs(await (await request.get(m)).text())))).flat();
  expect(paths.length).toBeGreaterThan(15);

  const titles = new Set<string>();
  const descriptions = new Set<string>();
  for (const path of paths) {
    const page = await read(request, path);
    expect(page.status, path).toBe(200);
    expect(page.robots, path).toBeUndefined();
    expect(page.canonical, path).toBe(path === "/" ? SITE : SITE + path);
    expect(page.image, path).toBe(`${SITE}/preview.png`);
    titles.add(page.title!);
    descriptions.add(page.description!);
  }
  expect(titles.size).toBe(paths.length);
  expect(descriptions.size).toBe(paths.length);
  expect((await request.get("/preview.png")).status()).toBe(200);
});

test("the home page carries the tags that prove to Google and Bing we own the site", async ({ request }) => {
  const html = await (await request.get("/")).text();
  const head = html.slice(0, html.indexOf("</head>"));
  expect(head).toMatch(/<meta name="google-site-verification" content="[\w-]{43}"/);
  expect(head).toMatch(/<meta name="msvalidate.01" content="[0-9A-F]{32}"/);
});

test("an address that isn't a page answers 404", async ({ request }) => {
  for (const path of ["/nope", "/statute/nonsense", "/statute/00000000-0000-4000-8000-000000000000", "/sitemaps/xx.xml"]) {
    expect((await request.get(path)).status(), path).toBe(404);
  }
});

test("the www address moves to the main one, keeping the page", async ({ request }) => {
  const res = await request.get("/search?topic=work", { headers: { host: "www.usalawexplained.com" }, maxRedirects: 0 });
  expect(res.status()).toBe(308);
  expect(res.headers().location).toBe(`${SITE}/search?topic=work`);
});

test("typed searches, mixed filters and places without laws are not listed", async ({ request }) => {
  for (const path of ["/search", "/search?q=school", "/search?topic=school&jurisdiction=ca", "/search?jurisdiction=oh", "/search?jurisdiction=springfield"]) {
    const page = await read(request, path);
    expect(page.robots, path).toBe("noindex, follow");
    expect(page.canonical, path).toBeUndefined();
  }
});

test("a law's page tells search engines what it is, and nothing we don't know", async ({ request }) => {
  const path = await findLaw(request, "18 U.S.C. § 1001");
  const page = await read(request, path);
  expect(page.title).toContain("18 U.S.C. § 1001: ");
  const law = page.jsonLd.find((x) => x["@type"] === "Legislation")!;
  expect(law).toMatchObject({ url: SITE + path, legislationIdentifier: "18 U.S.C. § 1001" });
  expect(law).not.toHaveProperty("legislationLegalForce");
  expect(page.jsonLd.some((x) => x["@type"] === "BreadcrumbList")).toBe(true);
});

test("a struck-down law says so in its description", async ({ request }) => {
  const page = await read(request, await findLaw(request, "Cal. Penal Code § 286.5"));
  expect(page.description).toMatch(/^Struck down by a court\. /);
});

test("an older version of a law is not listed, and the current one is", async ({ request }) => {
  const path = await findLaw(request, "Cal. Example Code § 1");
  const html = await (await request.get(path)).text();
  const versions = [...new Set([...html.matchAll(/\?version=([0-9a-f-]+)/g)].map((m) => m[1]))];
  expect(versions.length).toBeGreaterThan(0);
  expect((await read(request, `${path}?version=${versions[0]}`)).robots).toBe("noindex, follow");
  expect((await read(request, path)).canonical).toBe(SITE + path);
});
