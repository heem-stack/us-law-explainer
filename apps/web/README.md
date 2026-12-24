# Frontend

Owns: the public-facing Next.js app — search, browse-by-jurisdiction, statute
detail pages, legal-status badges, the disparity panel, reading-level toggle,
read-aloud, and accessibility (WCAG 2.2 AA floor).

See `docs/mvp-tech-spec.md` §9 for the full spec. Build against the API
contract documented in `apps/api/README.md` (and mock it locally until the
API is live, rather than blocking on it).

Hard rule: the legal-status badge and the disparity panel must be visually
and structurally separate UI elements — never merge them into one score.

## Development

```bash
npm install
npm run dev
```

The app runs against mock data via `src/lib/api/` until the real API
(`apps/api`) is live. Swap the mock client for a real `fetch`-based client
by changing `src/lib/api/client.ts` — every page consumes the typed
interface in `src/lib/api/types.ts`, not the mock implementation directly.

## Structure

- `src/app/` — Next.js App Router routes (pages)
- `src/components/` — shared UI components
- `src/lib/api/` — typed API client + mock data (swappable for the real API)
- `src/lib/a11y/` — accessibility helpers (reading-level, TTS)
