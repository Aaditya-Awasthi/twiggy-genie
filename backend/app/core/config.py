from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://twiggy:twiggy@localhost:5433/twiggy"
    jwt_secret: str = "dev-only-change-me"
    jwt_expire_minutes: int = 60 * 24
    eval_token_enabled: bool = True  # exposes POST /api/eval/token for organiser tests
    google_api_key: str = ""
    groq_api_key: str = ""


settings = Settings()