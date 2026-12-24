from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./review_dev.db"

    courtlistener_api_key: str = ""
    courtlistener_base_url: str = "https://www.courtlistener.com/api/rest/v4"

    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "law-explainer-review"


settings = Settings()
