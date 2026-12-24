# Frontend

Owns: the public-facing Next.js app — search, browse-by-jurisdiction, statute
detail pages, legal-status badges, the disparity panel, reading-level toggle,
read-aloud, and accessibility (WCAG 2.2 AA floor).

See `docs/mvp-tech-spec.md` §9 for the full spec. Build against the API
contract documented in `apps/api/README.md` (and mock it locally until the
API is live, rather than blocking on it).

Hard rule: the legal-status badge and the disparity panel must be visually
and structurally separate UI elements — never merge them into one score.
