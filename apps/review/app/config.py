from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./review_dev.db"

    # "name:password,name2:password2". Required unless DATABASE_URL is sqlite;
    # see app/auth.py.
    review_users: str = ""

    courtlistener_api_key: str = ""
    courtlistener_base_url: str = "https://www.courtlistener.com/api/rest/v4"

    # The "Draft with AI" button is only shown when both are set. The address of a
    # model server of our own; see app/services/llm_drafting.py.
    draft_model_url: str = ""
    draft_model: str = ""

    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "law-explainer-review"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


settings = Settings()
