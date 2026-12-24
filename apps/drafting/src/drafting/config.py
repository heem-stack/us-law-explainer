from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# A relative "env_file='.env'" resolves against the process's current working
# directory, not this package's location -- apps/ingestion/state hit exactly
# this bug (see its config.py). Resolve the repo-root .env by absolute path
# instead: this file lives at apps/drafting/src/drafting/config.py, four
# directories below the repo root.
_REPO_ROOT_ENV_FILE = Path(__file__).resolve().parents[4] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_REPO_ROOT_ENV_FILE, extra="ignore")

    postgres_database_url: str = ""

    # Local Ollama (not a hosted API, no key needed) -- the user's explicit
    # choice, relayed via the review-workstream session: no cloud LLM
    # account, open-source model run locally instead.
    ollama_base_url: str = "http://localhost:11434"

    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "law-explainer-drafting"


settings = Settings()
