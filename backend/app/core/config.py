from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-change-me-use-32-plus-chars"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # set to "production" on the server
    database_url: str = "postgresql+asyncpg://twiggy:twiggy@127.0.0.1:5433/twiggy"
    jwt_secret: str = DEV_JWT_SECRET
    jwt_expire_minutes: int = 60 * 24
    eval_token_enabled: bool = True  # exposes POST /api/eval/token for organiser tests
    eval_token_expire_minutes: int = 60 * 24 * 7
    sim_time_scale: float = 30.0  # simulated minutes run this many times faster than real time
    simulator_enabled: bool = True  # background loop that persists order status changes
    confirmation_ttl_seconds: int = 600  # how long a preview_order confirmation id stays valid
    data_dir: str = ""  # folder holding restaurants.json / dishes.json (default: <repo>/data)
    google_api_key: str = ""  # free key from Google AI Studio (primary model)
    groq_api_key: str = ""  # free key from console.groq.com (fallback model)
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"  # comma separated
    llm_primary: str = "groq"  # "groq" or "gemini": which model answers first
    gemini_model: str = "gemini-3.8-flash"
    groq_model: str = "llama-3.3-70b-versatile"
    # How hard the models "think" before answering. Less thinking = fewer tokens, faster, and
    # fewer rate-limit errors. Empty string = the provider default.
    gemini_reasoning_effort: str = "medium"  # minimal, low, medium, high, xhigh
    groq_reasoning_effort: str = "low"  # low, medium, high (gpt-oss models only)
    groq_stt_model: str = "whisper-large-v3-turbo"  # speech to text for the mic button
    agent_max_steps: int = 12  # model calls allowed in one chat turn

    def resolved_data_dir(self) -> Path:
        if self.data_dir:
            return Path(self.data_dir)
        return Path(__file__).resolve().parents[3] / "data"


settings = Settings()

if settings.app_env == "production" and settings.jwt_secret == DEV_JWT_SECRET:
    raise RuntimeError("JWT_SECRET must be set to a strong random value in production")
