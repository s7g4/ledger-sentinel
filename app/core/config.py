from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    DATABASE_URL: str
    REDIS_URL: str
    # Optional: when unset, the pipeline runs in demo mode — a deterministic
    # rule-based classifier/narrative generator stands in for Gemini so the
    # full pipeline works with zero API keys.
    GEMINI_API_KEY: str | None = None
    UPLOAD_DIR: str = "./uploads"

    @property
    def demo_mode(self) -> bool:
        return not self.GEMINI_API_KEY


settings = Settings()  # type: ignore[call-arg]
