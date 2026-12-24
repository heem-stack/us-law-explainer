from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    legiscan_api_key: str = ""
    ny_senate_api_key: str = ""


settings = Settings()
