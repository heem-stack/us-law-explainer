# Infra & Deployment

## Source control: GitHub

Repo: https://github.com/heem-stack/us-law-explainer (public)

`master` is the shared integration branch. Until each workstream has its own
isolated git worktree, **do not run `git checkout`/`git switch`/create new
branches** — this working directory was shared by multiple sessions early on
and a branch switch changes files out from under everyone else. Commit
directly to whatever is checked out (should always be `master`).

## Database: PostgreSQL

Per `docs/mvp-tech-spec.md` §4 — Postgres 16+ with the `pgvector` extension,
not a document or graph database. **Still needs a managed hosting decision**
(e.g. Supabase, Neon, Railway, or a self-hosted instance) — Cloudflare does
not offer managed Postgres itself. `apps/api/README.md` has local dev setup
via Docker (`pgvector/pgvector:pg16` image) in the meantime.

If the API ever runs on Cloudflare Workers rather than a conventional
container host, Cloudflare Hyperdrive would sit in front of the Postgres
instance to make that connection fast from the edge — not needed for local
dev or a conventionally-hosted API.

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
- CI for the Python workstreams (apps/api, apps/ingestion/*, apps/review) —
  GitHub Actions is the natural default given GitHub is already the source
  host, but nothing is configured yet.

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
