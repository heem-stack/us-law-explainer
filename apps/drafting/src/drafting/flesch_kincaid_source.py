"""Re-exports apps/review's Flesch-Kincaid scorer by genuine import, not a copy.

Unlike llm_tracing.py (see its module docstring for why that one IS a copy),
apps/review/app/services/flesch_kincaid.py has no config coupling or other
side effects -- it's a pure, self-contained implementation of the published
formula with no imports besides `re`. Importing it directly avoids
duplicating and risking drift on real scoring logic, which is exactly what
the project brief asked this package to reuse.

apps/review isn't pip-installable (no pyproject.toml; its top-level module
is named `app`, generic enough to collide with other apps in this monorepo
on sys.path), so this adds apps/review's directory to sys.path by its
position relative to this file -- this repo is always checked out as one
monorepo tree (every sibling ingestion package already assumes the same
thing; see apps/ingestion/state/src/state_ingestion/config.py's comment on
resolving the repo-root .env the same way), so the relative path is stable.
"""
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
_REVIEW_APP_DIR = _REPO_ROOT / "apps" / "review"

if str(_REVIEW_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_REVIEW_APP_DIR))

from app.services.flesch_kincaid import (  # noqa: E402  (import must follow the sys.path edit above)
    flesch_kincaid_grade,
    in_target_band,
)

__all__ = ["flesch_kincaid_grade", "in_target_band"]
