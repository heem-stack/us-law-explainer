from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="API_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5544/law_explainer"
    embedding_dim: int = 1536
    # Comma-separated list of origins allowed to call this API from a
    # browser (apps/web's deployed origin(s)). Needed for the frontend to
    # actually be able to fetch from this API once both are deployed
    # separately -- without it, every browser request from apps/web's own
    # origin is silently blocked by CORS, which would look identical to
    # "the API isn't reachable" from the frontend's point of view.
    allowed_origins: str = "http://localhost:3000"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


settings = Settings()
