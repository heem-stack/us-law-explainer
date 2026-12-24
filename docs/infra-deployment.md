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

Done. The zone was added to Cloudflare and Squarespace's nameservers were
switched to Cloudflare's (`koa.ns.cloudflare.com`, `novalee.ns.cloudflare.com`)
on 2026-12-24. DNSSEC was disabled at Squarespace to allow the nameserver
change (standard for this kind of migration) — **re-enable DNSSEC on the
Cloudflare side** (Cloudflare dashboard → DNS → Settings → DNSSEC) once the
zone shows `active`; it does not carry over automatically.

- `usalawexplained.com` and `www.usalawexplained.com` both have proxied
  CNAME records pointing at `us-law-explainer.pages.dev`
- Both are registered as custom domains on the Cloudflare Pages project
  (status `initializing` until nameserver propagation completes and
  Cloudflare issues the certificate — can take up to 48 hours per
  Squarespace's own estimate, often much faster)
- **The frontend isn't actually deployable yet** (see the Next.js adapter
  gap above), so the domain will show an error page until that's resolved
  and a build succeeds — expected, not a sign anything here is broken.

## What's NOT yet decided

- Which managed Postgres provider.
- Whether the backend API deploys as a container (e.g. Fly.io, Railway) or
  gets ported to Cloudflare Workers (a bigger lift for a Python/FastAPI app
  — Workers' Python support via Pyodide is still immature per the research
  that fed this project's tech spec).
- CI for the Python workstreams (apps/api, apps/ingestion/*, apps/review) —
  GitHub Actions is the natural default given GitHub is already the source
  host, but nothing is configured yet.
