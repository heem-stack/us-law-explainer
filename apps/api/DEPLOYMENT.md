# Deploying apps/api

Written in response to a project-wide finding that `usalawexplained.com`
(see `docs/infra-deployment.md` at the repo root) is live on
`apps/web`/Cloudflare, but `apps/api` has never been deployed anywhere
reachable — the frontend is rendering hardcoded mock data because there is
nothing real for it to call. This documents what's needed to deploy
`apps/api` itself; it does not provision any cloud infrastructure (no
accounts, projects, or resources were created by this).

## Verified: the app runs correctly against a real Postgres instance

Not just the test-fixture Postgres the pytest suite uses (which is itself
a real Postgres+pgvector container, not SQLite or a mock) — as an extra
step for this deployment-readiness check, the actual production container
image was built and run end-to-end:

```
docker build -t law-explainer-api:qa-pass .
docker run -d --network <shared-network> \
  -e API_DATABASE_URL="postgresql+psycopg://postgres:postgres@law_explainer_pg:5432/law_explainer" \
  -p 8077:8000 law-explainer-api:qa-pass
```

Confirmed via real HTTP requests (not the in-process `TestClient`) against
the running container, talking to Postgres over the Docker network (not
localhost):

- `GET /health` → `{"status":"ok"}`
- `GET /jurisdictions` → real seeded rows
- `GET /search?q=18 U.S.C. § 1001` → correct citation match
- `alembic upgrade head` ran automatically on container start (the
  Dockerfile's `CMD`) and correctly no-opped since migrations were already
  current — confirming the migration-on-boot step is safe to run every
  deploy.
- CORS: an `OPTIONS` preflight from an allowed origin
  (`http://localhost:3000`, the default) gets `access-control-allow-origin`
  back; a preflight from an unlisted origin does not — confirms the
  previously-missing CORS layer (added as part of this pass, see
  `QA_REPORT.md`) is both necessary (nothing worked without it) and
  correctly scoped (not a wildcard).

## What's needed to actually deploy

### 1. A container host

The app is a standard Python/FastAPI container (`Dockerfile` in this
directory, already verified above). Per `docs/infra-deployment.md`,
Cloudflare Workers' Python support is immature and wasn't chosen even for
consideration — this needs a conventional container host. Reasonable
options, roughly in order of "least setup for this project's scale":

- **Fly.io** — deploys a `Dockerfile` directly (`fly launch` detects it
  automatically), has a free/cheap tier sufficient for MVP traffic, and can
  colocate the app in the same region as whichever Postgres provider is
  chosen to minimize latency.
- **Railway** — same category (Dockerfile-native, generous free tier),
  slightly more opinionated UI; also offers its own managed Postgres
  if the team wants app + DB on one platform.
- Any other container host (Render, a plain VM, etc.) works identically
  since this is a standard Dockerfile with no platform-specific code.

### 2. A managed Postgres provider with pgvector support

Still an open decision per `docs/infra-deployment.md`. Requirements: the
`vector` extension must be installable (`CREATE EXTENSION vector`, run by
migration `0001`), and ideally Postgres 16+. Options that satisfy this:

- **Supabase** — this session already has read access to an existing
  Supabase account/organization (via this environment's Supabase MCP
  connector) with ~9 other projects, none for this one yet. Supabase
  natively supports pgvector and is a reasonable default if the team
  wants to keep using an account they already operate elsewhere. Creating
  a new project there is a real, billable action this QA pass
  deliberately did not take — flagging it as the most readily available
  option, not actioning it.
- **Neon** — serverless Postgres, native pgvector support, generous free
  tier, scale-to-zero (relevant if traffic is low/spiky early on).
  No existing account access found in this environment.
  Railway Postgres also works if colocating with Railway's app hosting.

### 3. Environment variables

All of these map to `app/config.py` (prefix `API_`, loaded from the
environment or a `.env` file — see `.env.example` in this directory):

| Variable | Required | Example | Notes |
|---|---|---|---|
| `API_DATABASE_URL` | Yes | `postgresql+psycopg://user:pass@host:5432/dbname` | Must use the `postgresql+psycopg://` scheme (psycopg3), not bare `postgresql://`. Get this from whichever Postgres provider is chosen. |
| `API_ALLOWED_ORIGINS` | Yes, for the frontend to work | `https://usalawexplained.com,https://www.usalawexplained.com` | Comma-separated. Added in this QA pass -- previously **no CORS configuration existed at all**, which would have silently blocked every browser request from apps/web once it tried to call a deployed API, indistinguishable from "the API is down." Defaults to `http://localhost:3000` (local Next.js dev) if unset -- **must be overridden in production** to the real frontend origin(s), or no real browser traffic will get through. |
| `API_EMBEDDING_DIM` | No | `1536` | Only needs to change if a different embedding model (with a different output dimension) replaces the placeholder in `app/services/embeddings.py`. |

### 4. Deploy steps (once a host + Postgres provider are chosen)

```bash
# One-time: enable the extension if the provider doesn't do it automatically
# (the migration also runs `CREATE EXTENSION IF NOT EXISTS vector`, so this
# is only needed if the provider's permissions model blocks that from the
# app's own DB user -- Supabase and Neon both allow it by default).

# Build and push the image (host-specific -- `fly deploy`, `railway up`,
# or `docker build` + push to a registry the host pulls from).

# Set API_DATABASE_URL and API_ALLOWED_ORIGINS in the host's env/secrets.

# The Dockerfile's CMD runs `alembic upgrade head` before starting uvicorn
# on every boot, so migrations apply automatically on deploy -- no
# separate migration step needed.

# Optional: seed fixture data for a staging environment only
# (scripts/seed.py) -- do not run against a production database that will
# receive real ingested data from the ingestion workstreams.
```

### 5. What this QA pass did NOT do

- Did not create a Supabase project, Fly/Railway app, or any other cloud
  resource.
- Did not change DNS, touch `docs/infra-deployment.md`'s existing
  Cloudflare/GitHub setup, or interact with the live
  `usalawexplained.com` deployment.
- Did not decide the Postgres provider or container host on the team's
  behalf -- documented the options and what each needs so whoever
  coordinates the actual deploy can decide quickly.
