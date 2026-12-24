# Backend API + Database Schema

Owns: PostgreSQL schema + migrations, the REST API, and hybrid search.

See `docs/mvp-tech-spec.md` §4 (schema), §5 (search), §8 (API layer) for the
full spec this workstream implements. Stack: Python (FastAPI recommended),
PostgreSQL 16+ with the `pgvector` extension.

Build this first among the workstreams — the other apps depend on this
schema being stable (even if only documented as a contract early on, before
the DB is live).
