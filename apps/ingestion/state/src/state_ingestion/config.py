from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# A relative "env_file='.env'" resolves against the process's current
# working directory, not this package's location -- so it silently failed
# to load the repo-root .env whenever the process was started from anywhere
# other than the repo root, including this package's own documented setup
# instructions ("cd apps/ingestion/state" first, per README.md). Resolve an
# absolute path instead, independent of cwd: this file lives at
# apps/ingestion/state/src/state_ingestion/config.py, five directories
# below the repo root.
_REPO_ROOT_ENV_FILE = Path(__file__).resolve().parents[5] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_REPO_ROOT_ENV_FILE, extra="ignore")

    legiscan_api_key: str = ""
    ny_senate_api_key: str = ""
    postgres_database_url: str = ""


settings = Settings()
