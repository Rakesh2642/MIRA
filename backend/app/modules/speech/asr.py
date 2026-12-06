import time
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import httpx

from app.core.config import get_settings


@dataclass
class TranscriptEvent:
    text: str
    language: str
    confidence: float
    model_id: str
    model_version: str
    latency_ms: int
    is_final: bool = True


class FasterWhisperAdapter:
    """MIT-licensed faster-whisper (CTranslate2) ASR adapter for English & multilingual fallback."""

    model_id = "faster-whisper"

    def __init__(self, model_size: str = "base", device: str = "cpu") -> None:
        self.model_size = model_size
        self.device = device
        self._model = None

    @property
    def is_available(self) -> bool:
        try:
            import faster_whisper  # noqa: F401

            return True
        except ImportError:
            return False

    def _ensure_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            compute_type = "int8" if self.device == "cpu" else "float16"
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=compute_type,
            )
        return self._model

    def transcribe_file(self, audio_path: str | Path, language: str | None = None) -> TranscriptEvent:
        start = time.perf_counter()
        model = self._ensure_model()
        segments, info = model.transcribe(
            str(audio_path),
            language=language,
            vad_filter=True,
        )
        text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return TranscriptEvent(
            text=text,
            language=info.language or language or "en",
            confidence=round(float(getattr(info, "language_probability", 0.85)), 3),
            model_id=f"{self.model_id}:{self.model_size}",
            model_version="1.2.1",
            latency_ms=elapsed_ms,
        )


class IndicConformerAdapter:
    """AI4Bharat IndicConformer ASR adapter (MIT) for Tamil, Telugu, and Hindi."""

    model_id = "ai4bharat/indicconformer"
    supported_languages: ClassVar[set[str]] = {"ta", "te", "hi"}

    def __init__(self, endpoint_url: str = "") -> None:
        self.endpoint_url = endpoint_url.strip()

    @property
    def is_available(self) -> bool:
        return bool(self.endpoint_url)

    async def transcribe_bytes(
        self, audio_bytes: bytes, language: str = "ta", filename: str = "audio.wav"
    ) -> TranscriptEvent:
        if not self.endpoint_url:
            raise RuntimeError("INDIC_CONFORMER_ENDPOINT is not configured.")
        start = time.perf_counter()
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                self.endpoint_url,
                data={"language": language},
                files={"file": (filename, audio_bytes, "audio/wav")},
            )
            resp.raise_for_status()
            payload = resp.json()
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return TranscriptEvent(
            text=str(payload.get("text", "")).strip(),
            language=str(payload.get("language", language)),
            confidence=float(payload.get("confidence", 0.9)),
            model_id=self.model_id,
            model_version=str(payload.get("model_version", "v1")),
            latency_ms=elapsed_ms,
        )


class ASRRouter:
    """Routes Indic segments to IndicConformer and English/fallback to faster-whisper."""

    def __init__(self) -> None:
        settings = get_settings()
        self.indic = IndicConformerAdapter(endpoint_url=settings.INDIC_CONFORMER_ENDPOINT)
        self.whisper = FasterWhisperAdapter(
            model_size=settings.ASR_WHISPER_MODEL,
            device=settings.ASR_WHISPER_DEVICE,
        )

    def select_engine(self, language_hint: str | None = None) -> str:
        if language_hint in self.indic.supported_languages and self.indic.is_available:
            return self.indic.model_id
        if self.whisper.is_available:
            return f"{self.whisper.model_id}:{self.whisper.model_size}"
        return "unavailable"

    def health(self) -> dict[str, object]:
        return {
            "primary_indic_asr": {
                "model_id": self.indic.model_id,
                "license": "MIT",
                "configured": self.indic.is_available,
                "languages": sorted(self.indic.supported_languages),
            },
            "fallback_asr": {
                "model_id": f"{self.whisper.model_id}:{self.whisper.model_size}",
                "license": "MIT",
                "installed": self.whisper.is_available,
                "device": self.whisper.device,
            },
        }
