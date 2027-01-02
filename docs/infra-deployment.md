# Infra & Deployment

## Source control: GitHub

Repo: https://github.com/heem-stack/us-law-explainer (public)

`master` is the shared integration branch. Until each workstream has its own
isolated git worktree, **do not run `git checkout`/`git switch`/create new
branches** — this working directory was shared by multiple sessions early on
and a branch switch changes files out from under everyone else. Commit
directly to whatever is checked out (should always be `master`).

## Database: PostgreSQL — Neon

Per `docs/mvp-tech-spec.md` §4 — Postgres 16+ with the `pgvector` extension.
Done. Hosted on **Neon** (project `us-law-explainer`, `calm-meadow-44016384`,
region AWS US East 2/Ohio, free plan). `pgvector` enabled (`CREATE EXTENSION
vector`), all three Alembic migrations applied, seed data loaded.

Note on Cloudflare Hyperdrive: it was considered as part of a "stay on
Cloudflare where possible" preference, but it **does not apply here** —
Hyperdrive only accelerates database access from inside a Cloudflare
Worker, and `apps/api` runs as a conventional Python container (Workers'
Python support via Pyodide is still immature per the research behind this
project's tech spec), not as a Worker. The connection from Railway directly
to Neon's pooled endpoint is the right architecture as-is; Hyperdrive would
only become relevant if the API itself were ever ported to Workers.

## Backend hosting: Railway

`apps/api` is deployed on **Railway** (project `surprising-mindfulness`,
service `us-law-explainer`), connected to this GitHub repo, root directory
`/apps/web`'s sibling `/apps/api`, builder set to **Dockerfile** (not
Railway's default Railpack) since a tested `Dockerfile` already existed.
Auto-deploys on every push to `master`.

- **Live URL:** https://us-law-explainer-production.up.railway.app
- Environment variables set on the service: `API_DATABASE_URL` (Neon pooled
  connection string), `API_ALLOWED_ORIGINS` (the two usalawexplained.com
  origins). `API_EMBEDDING_DIM` is no longer read and can be removed.
- **When a new version takes over**, the API is gone for some seconds: on
  2 January 2027, 38 of 100 searches failed in that gap. The site now asks
  again for up to about 20 seconds (`real-client.ts`), so a reader waits
  instead of seeing an error. To close the gap itself, set in the service's
  settings: healthcheck path `/health` with the variable `PORT=8000`, and a few
  seconds of overlap and draining. Railway no longer reads these from a file
  in the repository (`railway.json` ended on 1 January 2027).
- Verified end-to-end with real HTTP requests against real seeded data
  (`/health`, `/search`, `/jurisdictions`, `/statute/:id` all confirmed
  working) before and after the frontend was wired to it.

## Frontend now serves real data, not mock data

As of commit `9aa2b53`/`cee97c7`, `apps/web`'s `NEXT_PUBLIC_API_BASE_URL` is
set (on the Cloudflare Workers Builds trigger's environment variables) to
the Railway URL above, so `src/lib/api/client.ts` uses the real fetch-based
client (`real-client.ts`) instead of `mock-client.ts` in production. Local
dev with no backend configured still falls back to the mock client
automatically. Verified live on usalawexplained.com: real statute text,
effective dates, reading levels, and curated disparity findings all render
correctly. This closes the single biggest finding from the project-wide QA
pass (the live site had been running entirely on undisclosed mock data).

Every page carries a notice (`SiteNotice`) that the site does not hold every
U.S. law, with a link to `/coverage`, which lists what it holds and lacks.

The seed data named above includes made-up laws, reviews and a made-up
disparity finding. Migration 0005 deletes it from the production database, and
`seed.py` now refuses to run against anything but a local one.

## Frontend hosting: Cloudflare Workers (not Pages)

**Superseded the original Pages-based plan.** `@cloudflare/next-on-pages` caps
at Next.js 15.5.2 and this project is on Next 16.5.3 — incompatible, not a
config issue. The working setup uses `@opennextjs/cloudflare` instead, which
deploys as a Cloudflare Worker via Workers Builds (Cloudflare's own git-connected
CI), not through classic Pages.

- **Worker:** `us-law-explainer-web` → https://us-law-explainer-web.heem-93d.workers.dev
- **Workers Builds:** connected to the GitHub repo (`heem-stack/us-law-explainer`),
  `master` branch, root directory `/apps/web`, build command
  `npx opennextjs-cloudflare build`, deploy command `npx wrangler deploy`.
  Auto-deploys on every push to master; verified end-to-end with a real build
  (`build_outcome: success`).
- **R2 bucket** `web-opennext-cache` — OpenNext's incremental cache. Deliberately
  deleted and recreated once (2026-12-24) for a clean audit trail after an
  `@opennextjs/cloudflare migrate` scaffolder silently auto-created it (see
  the security note below) — same name/config either way.
- The original Cloudflare Pages project (`us-law-explainer`,
  `us-law-explainer.pages.dev`) still exists but is **unused** — its custom
  domain mappings were removed in favor of the Worker. Safe to delete later;
  left in place for now in case anything still references it.

**Security note for the record:** during initial setup, running
`npx @opennextjs/cloudflare migrate` silently triggered an interactive
`wrangler login`, authenticating to the real Cloudflare account with broad
scopes (including `billing:write`) without being asked. It was caught
immediately (`wrangler logout` run right after, only a read-only `whoami`
check performed with the live credential) and is noted here so it isn't
a surprise if `npx @opennextjs/cloudflare`/`wrangler` triggers it again in
this environment. The one-time bootstrap deploy that got the Worker's first
version live was done instead with a narrowly scoped, 7-day-expiring API
token (Workers/R2 only, this account, no billing access) created manually
through the dashboard; it was not reused for anything after that deploy and
the token file (`apps/web/.env.local`) has since been deleted. Ongoing
deploys use Workers Builds' own internally-managed build token, not this one.

## DNS / custom domain: usalawexplained.com

Done and verified live. The zone was added to Cloudflare and Squarespace's
nameservers were switched to Cloudflare's (`koa.ns.cloudflare.com`,
`novalee.ns.cloudflare.com`) on 2026-12-24. DNSSEC was disabled at Squarespace
to allow the nameserver change (standard for this kind of migration) —
**re-enable DNSSEC on the Cloudflare side** (dashboard → DNS → Settings →
DNSSEC); it does not carry over automatically.

- `usalawexplained.com` and `www.usalawexplained.com` are both attached as
  **Worker Custom Domains** (not Pages custom domains, not plain CNAME
  records — Cloudflare manages the DNS and TLS cert for these automatically)
  pointing at `us-law-explainer-web`.
- Confirmed live: https://usalawexplained.com renders the real home page.

## What's NOT yet decided

- Which managed Postgres provider.
- Whether the backend API deploys as a container (e.g. Fly.io, Railway) or
  gets ported to Cloudflare Workers (a bigger lift for a Python/FastAPI app
  — Workers' Python support via Pyodide is still immature per the research
  that fed this project's tech spec).

## Loading the laws

The "Load laws" GitHub workflow runs `apps/ingestion/engine` against the live
database, by hand or monthly for federal law. Nothing else can reach that
database, so this is the way in.

1. Give the database room. The full set (2.5 million sections, state
   regulations included) needs about 12 GB; Neon's Free plan stops at 1 GB per project
   (https://neon.com/docs/introduction/plans, read 2026-12-25), after which
   writes fail and reads keep working.
2. Add the repository secret `LAW_DATABASE_URL`: the direct (not pooled)
   connection string, with a role that may write.
3. Run the workflow with `all` the first time. On the Free plan, `US-constitution US-statutes`
   is what fits; set the repository variable `LAW_MONTHLY_CODES` to the same. `GET /coverage` then shows what loaded.

The last step fills `law_meaning`, which search by meaning reads (about 0.4 GB
for the full set). `python apps/api/scripts/build_meaning.py` does the same.

`regulations` loads the state regulations. They come page by page from each
state's site, so they are slow: some states take an hour or more, and Virginia, which asks
for 10 seconds between pages, about 6 hours. Name a few states at a time, and load
Virginia by itself (`VA-regulations`). The step stops after 5 hours
and keeps the pages it fetched; run the same places again with "carry_on" ticked
to finish. Because of this, prefer naming places over `all`.

Illinois asks for 10 seconds between its 54,700 files, about 6 days, and Texas
takes about 2. For those, run "Collect pages" with the place (`IL-regulations`).
It reads for 5 hours, keeps the pages and starts itself again until it has them
all, then starts "Load laws". Other loads can run meanwhile. Cancel a run to stop
the series. Start it again before the kept pages expire (GitHub deletes a cache
that nothing used for 7 days) to go on from there.

It can be repeated or stopped at any point: each place loads whole or not at
all, and laws already held stay as they are.

## Launch gates (must resolve before any public-reachable deployment)

- **apps/review has zero authentication/authorization.** Anyone with network
  access to it could invoke the human-review approval endpoints. Fine as
  long as it's never deployed anywhere reachable beyond trusted operators
  (e.g. localhost/VPN-only); **not** fine for any public or semi-public
  deployment. Add real auth (even a simple shared-secret/basic-auth layer
  at minimum) before apps/review is ever exposed beyond that.
- Outside counsel review of the UPL and defamation-adjacent risk areas
  (already flagged in `docs/mvp-tech-spec.md` §11) — unresolved, and more
  urgent once real (non-mock) data goes live.
