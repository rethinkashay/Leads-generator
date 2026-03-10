"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Global application settings.

    Values are read from environment variables or an `.env` file located in
    the project root.  Defaults are tuned for local development.
    """

    APP_NAME: str = "LeadGen AI"
    DEBUG: bool = True
    DATABASE_URL: str = "sqlite+aiosqlite:///./leadgen.db"

    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    # ── Gemini AI ─────────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GEMINI_TEMPERATURE: float = 0.1
    GEMINI_MAX_RETRIES: int = 3
    GEMINI_TIMEOUT_S: int = 30
    GEMINI_MAX_INPUT_CHARS: int = 12_000

    # ── Scraper ───────────────────────────────────────────────────────────
    SCRAPER_TIMEOUT_MS: int = 15_000
    SCRAPER_CONCURRENCY: int = 5
    SCRAPER_HEADLESS: bool = True

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
