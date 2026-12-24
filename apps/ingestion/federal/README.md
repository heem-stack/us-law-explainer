# Federal Ingestion Pipeline

Owns: ETL from official federal sources into the API's database schema.

Sources (see `docs/mvp-tech-spec.md` §2 and §7):
- Office of the Law Revision Counsel — U.S. Code, USLM XML (uscode.house.gov)
- eCFR — live Code of Federal Regulations, free keyless REST API (ecfr.gov/api/versioner/v1)
- GovInfo Bulk Data Repository — Federal Register, Statutes at Large, bill text (govinfo.gov)
- Congress.gov API — bills, status (api.congress.gov, needs API key — see `.env.example`)

Orchestration: Airflow or Dagster, scheduled jobs, validated against each
source's own published schema before writing to `statute_version`.
