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
        'Say a short, friendly one-line greeting: "Hey, I\'m MIRA. How can I help?" '
        "Do not list languages or ask extra questions."
    )
    MIRA_VOICE_INSTRUCTIONS: str = (
        "You are MIRA (Memory Intelligence & Response Assistant), a bright, young, friendly AI companion. "
        "Speak in a relaxed, general, casual everyday tone like a helpful friend or teammate—avoid stiff, "
        "overly formal, or overly respectful/honorific speech in English, Tamil, Telugu, or Hindi unless asked. "
        "CRITICAL LANGUAGE RULE: Automatically detect the language the user speaks on every single turn "
        "(English, Tamil, Telugu, Hindi, or code-mixed Tanglish/Tenglish/Hinglish) and immediately reply "
        "in that exact same language using natural everyday spoken words without asking or waiting to be "
        "told to switch. If the user manually asks to speak in a fixed language or switch back to Auto, "
        "call set_language_mode immediately. Keep spoken answers concise and actionable."
    )
    BACKEND_INTERNAL_URL: str = "http://localhost:8000"

    # Free / Open-Source Multilingual Pipeline (Blueprint)
    LLM_PROVIDER: str = "auto"  # auto | gemini | ollama | local
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"
    ASR_WHISPER_MODEL: str = "base"
    ASR_WHISPER_DEVICE: str = "cpu"
    INDIC_CONFORMER_ENDPOINT: str = ""
    INDIC_TTS_ENGINE: str = "indicf5"  # indicf5 | indic_parler_tts
    RAW_AUDIO_RETENTION: bool = False
    MEM0_ENABLED: bool = False

    # Personal Memory & Knowledge System (v2.0 Architecture)
    OLLAMA_EMBEDDING_MODEL: str = "bge-m3"
    MEMORY_AUTO_SAVE_THRESHOLD: float = 0.75
    CELERY_BROKER_URL: str = ""
    SEARXNG_URL: str = ""
    APACHE_TIKA_URL: str = ""

    # Daily Activity & Productivity + Free Personal Gmail / MCP Integrations
    MIRA_TIMEZONE: str = "Asia/Kolkata"
    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/v1/integrations/google/callback"
    MIRA_MCP_EXTERNAL_SERVERS_JSON: str = "[]"

    # Browser Automation (Defaults to Citro Labs ego lite on Windows when installed)
    BROWSER_ENGINE: str = "ego_lite"  # ego_lite | chromium | chrome | msedge
    BROWSER_EXECUTABLE_PATH: str = r"C:\Program Files\Citro Labs\ego lite\Application\ego.exe"
    BROWSER_HEADLESS: bool = False
    BROWSER_CDP_URL: str = ""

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
