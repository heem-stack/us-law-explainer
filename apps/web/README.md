# Frontend

Owns the public website: search, browsing by place and topic, law pages, the
legal-status badge, the disparity panel, read-aloud, and accessibility (WCAG
2.2 AA floor). Spec: `docs/mvp-tech-spec.md` §9. Look and layout:
`docs/design-system.md`.

Hard rules:

- The legal-status badge and the disparity panel are separate elements. Never
  merge them into one score.
- No control may lead nowhere. If something isn't available, say so and link to
  the next best place, and add the case to `e2e/`.

## Development

```bash
npm install
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run dev
```

Without `NEXT_PUBLIC_API_BASE_URL` the site runs on a few sample laws
(`src/lib/api/mock-data.ts`) and says so on every page.

## Browser tests

`e2e/crawl.spec.ts` follows every link on the site and clicks every control on
the home page. `e2e/reader.spec.ts` walks through what a reader does. They need
an API whose database holds `apps/api/scripts/seed.py`'s made-up laws and
nothing else:

```bash
# in apps/api, against an empty local database
alembic upgrade head && python scripts/seed.py && uvicorn app.main:app

# here
export NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm run build && npm start &
npx playwright install chromium   # first time only
npm run e2e
```

## Search engines

`e2e/seo.spec.ts` checks all of this.

- Every page gets its title, description and one address from
  `pageMetadata()` in `src/lib/seo.ts`. What people typed, topic and place
  combined, and older versions of a law ask not to be listed.
- There is no `src/app/loading.tsx`, on purpose. A loading screen above a law
  page sends "200 OK" before we know whether the law exists, so a wrong address
  could never answer 404. `LinkPending` shows the wait inside the link instead.
- `/sitemap.xml` lists one sitemap per place, down to its titles and codes. The
  two million sections are left to be found by links. Crawlers reading them all
  would keep the database awake day and night, which costs money and could reach
  its spending limit.
- The home page carries tags that prove to Google Search Console and Bing
  Webmaster Tools that we own the site (`verification` in `src/app/page.tsx`).
  Both check again from time to time, so keep them.
- `public/preview.png` is the picture shown when someone shares a link.

## Structure

- `src/app/`: pages, plus the shared error and not-found screens
- `src/components/`: shared UI
- `src/lib/api/`: the typed API client (`real-client.ts`) and sample data
- `src/lib/us-states.ts`: states, and where each publishes its own laws
