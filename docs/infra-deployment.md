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

## Frontend hosting: Cloudflare Pages

- Project: `us-law-explainer` → **https://us-law-explainer.pages.dev**
- Connected to the GitHub repo, `master` branch, watching `apps/web/*`
- Root directory: `apps/web`; build command: `npm run build`

**Known gap, needs the web-frontend workstream's attention:** a plain
`next build` output is not directly deployable to Cloudflare Pages/Workers —
Next.js needs either the `@cloudflare/next-on-pages` adapter or the newer
OpenNext Cloudflare adapter (`vinext`) wired in first. See the
`cloudflare:nextjs-on-cloudflare` skill for the current recommended setup.
Until that's done, pushes to `master` will trigger a Pages build that likely
fails — that's expected and not a sign anything else is broken.

## DNS / custom domain: usalawexplained.com

The domain is registered and currently DNS-managed at Squarespace, **not yet
on Cloudflare**. Pointing it at this app means either:
1. Moving the zone to Cloudflare (change nameservers at Squarespace to
   Cloudflare's), which gives full Cloudflare features (WAF, caching) but
   is a bigger, less-easily-reversed change, or
2. Adding a CNAME at Squarespace's existing DNS pointing a subdomain (or the
   apex, if Squarespace supports ALIAS/ANAME) at
   `us-law-explainer.pages.dev`, which is lower-risk but loses some
   Cloudflare features.

**Not done yet, deliberately** — there's nothing worth serving at this
domain until the frontend actually builds and deploys successfully, and a
nameserver change during active early development adds propagation-delay
risk for no present benefit. Revisit once Pages is building green.

## What's NOT yet decided

- Which managed Postgres provider.
- Whether the backend API deploys as a container (e.g. Fly.io, Railway) or
  gets ported to Cloudflare Workers (a bigger lift for a Python/FastAPI app
  — Workers' Python support via Pyodide is still immature per the research
  that fed this project's tech spec).
- CI for the Python workstreams (apps/api, apps/ingestion/*, apps/review) —
  GitHub Actions is the natural default given GitHub is already the source
  host, but nothing is configured yet.
