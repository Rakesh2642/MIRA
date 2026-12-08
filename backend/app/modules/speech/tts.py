import re
import shutil
from dataclasses import dataclass
from typing import ClassVar

from app.core.config import get_settings


@dataclass
class TTSChunk:
    text: str
    language: str
    voice_id: str
    model_id: str
    speed: float = 1.0


def chunk_for_streaming(text: str, max_chars: int = 160) -> list[str]:
    """Split response into natural sentence chunks for low-latency TTS streaming."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return []
    sentences = re.split(r"(?<=[.!?।])\s+", cleaned)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if not current:
            current = sentence
        elif len(current) + 1 + len(sentence) <= max_chars:
            current = f"{current} {sentence}"
        else:
            chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks


class IndicF5Adapter:
    """AI4Bharat IndicF5 TTS adapter (MIT, reference audio prompt capable)."""

    model_id = "ai4bharat/IndicF5"
    license_name = "MIT"
    supported_languages: ClassVar[set[str]] = {"ta", "te", "hi"}

    @property
    def is_available(self) -> bool:
        try:
            import indicf5  # noqa: F401

            return True
        except ImportError:
            return False


class IndicParlerTTSAdapter:
    """AI4Bharat Indic Parler-TTS adapter (Apache-2.0, gated HF access notice)."""

    model_id = "ai4bharat/indic-parler-tts"
    license_name = "Apache-2.0 (gated HF terms)"
    supported_languages: ClassVar[set[str]] = {"en", "ta", "te", "hi"}

    @property
    def is_available(self) -> bool:
        try:
            import parler_tts  # noqa: F401

            return True
        except ImportError:
            return False


class PiperTTSAdapter:
    """Rhasspy Piper local offline neural TTS adapter (MIT)."""

    model_id = "rhasspy/piper"
    license_name = "MIT"

    @property
    def is_available(self) -> bool:
        if shutil.which("piper") is not None:
            return True
        try:
            import piper  # noqa: F401

            return True
        except ImportError:
            return False


class TTSRouter:
    """Selects TTS engine and per-language voice ID per VoiceProfile (Blueprint Sec 4)."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.indic_f5 = IndicF5Adapter()
        self.parler = IndicParlerTTSAdapter()
        self.piper = PiperTTSAdapter()

    def build_chunks(
        self,
        text: str,
        language: str,
        speed: float = 1.0,
        voice_override: str | None = None,
    ) -> list[TTSChunk]:
        per_lang_voice = {
            "en": self.settings.MIRA_VOICE_NAME,
            "ta": "indicf5-ta",
            "te": "indicf5-te",
            "hi": "indicf5-hi",
        }
        voice_id = voice_override or per_lang_voice.get(language, self.settings.MIRA_VOICE_NAME)
        model_id = (
            self.indic_f5.model_id
            if self.settings.INDIC_TTS_ENGINE == "indicf5" and language in self.indic_f5.supported_languages
            else self.parler.model_id
        )
        return [
            TTSChunk(
                text=part,
                language=language,
                voice_id=voice_id,
                model_id=model_id,
                speed=speed,
            )
            for part in chunk_for_streaming(text)
        ]

    def health(self) -> dict[str, object]:
        return {
            "selected_engine": self.settings.INDIC_TTS_ENGINE,
            "indicf5": {
                "model_id": self.indic_f5.model_id,
                "license": self.indic_f5.license_name,
                "installed": self.indic_f5.is_available,
            },
            "indic_parler_tts": {
                "model_id": self.parler.model_id,
                "license": self.parler.license_name,
                "installed": self.parler.is_available,
            },
            "piper_tts": {
                "model_id": self.piper.model_id,
                "license": self.piper.license_name,
                "installed": self.piper.is_available,
            },
            "indic_speak": {
                "model_id": "bodhan/indic-speak",
                "license": "Indic Open Model License v1.0",
                "status": "watchlist_only",
            },
        }
