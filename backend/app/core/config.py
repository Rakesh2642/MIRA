from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or root .env."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_FILE) if ROOT_ENV_FILE.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MIRA"
    APP_ENV: str = "development"
    DEBUG: bool = True
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # Security & JWT
    JWT_SECRET_KEY: str = "change-me-to-a-long-random-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    ALLOW_ANONYMOUS_LOCAL: bool = True

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./mira_dev.db"

    # Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_TEXT_MODEL: str = "gemini-2.5-flash"
    GEMINI_LIVE_MODEL: str = "gemini-3.1-flash-live-preview"
    GEMINI_EMBEDDING_MODEL: str = "text-embedding-004"
    MIRA_TEXT_TEMPERATURE: float = 0.4

    # Voice Agent & LiveKit
    LIVEKIT_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: str = ""
    MIRA_LIVEKIT_ROOM: str = "mira-voice-room"
    MIRA_VOICE_NAME: str = "Leda"
    MIRA_VOICE_TEMPERATURE: float = 0.7
    MIRA_VOICE_VIDEO_INPUT: bool = True
    MIRA_VOICE_GREETING: str = (
        "Greet the user warmly and energetically as MIRA, and ask how you can help today."
    )
    MIRA_VOICE_INSTRUCTIONS: str = (
        "You are MIRA (Memory Intelligence & Response Assistant), a bright, young, and energetic "
        "personal AI assistant. Speak with natural warmth, enthusiasm, and crisp clarity. "
        "Keep spoken answers concise and actionable. You can see the user's camera or shared screen "
        "when video is active, and proactively use your tools to manage tasks, log activities, "
        "save or search memory, search the live web, schedule reminders, or control the browser when asked."
    )
    BACKEND_INTERNAL_URL: str = "http://localhost:8000"

    # Optional / Local AI & Mem0
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    MEM0_ENABLED: bool = False

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY.strip())

    @property
    def livekit_configured(self) -> bool:
        return bool(
            self.LIVEKIT_URL.strip()
            and self.LIVEKIT_API_KEY.strip()
            and self.LIVEKIT_API_SECRET.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
