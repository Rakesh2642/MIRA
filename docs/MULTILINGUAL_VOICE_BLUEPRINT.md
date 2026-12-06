# MIRA / JARVIS Multilingual Voice Assistant — Production Research & Technical Blueprint (v1.0)

**Languages:** Tamil (`ta`), Telugu (`te`), Hindi (`hi`), and English (`en`)  
**Decision Summary:** Free and open-source self-hostable baseline; no paid APIs or paid inference required. Public always-on production hosting still requires compute, network, and operational capacity.

---

## Core Architecture Implemented in MIRA

1. **Audio & Real-Time Transport (`infra/livekit/`, `voice_agent/`)**: LiveKit WebRTC (supports both LiveKit Cloud free Build plan and self-hosted `livekit/livekit-server` Apache-2.0) with client-side WebRTC AEC/noise suppression and barge-in interruption handling.
2. **ASR Adapter Layer (`backend/app/modules/speech/asr.py`)**:
   - Primary Indic candidate: `IndicConformerAdapter` (AI4Bharat IndicConformer — MIT) for Tamil, Telugu, and Hindi.
   - English / fallback: `FasterWhisperAdapter` (`faster-whisper` / CTranslate2 — MIT).
   - Post-ASR normalization & hotword preservation via `IndicXlitNormalizer`.
3. **Language Policy & Everyday Speech (`backend/app/modules/language/service.py`)**:
   - Separates input detection (`ta`, `te`, `hi`, `en`, plus code-mixed `ta-en`, `te-en`, `hi-en`) from response policy (`auto` vs `preferred` + one-turn overrides).
   - Preserves `conversation_id` across mid-session language switches.
4. **Conservative Emotion Adaptation (`backend/app/modules/emotion/service.py`)**:
   - Ephemeral rule-based tone hints (`concise_and_direct`, `calm_and_supportive`, `warm_and_upbeat`, `neutral`) with explicit user correction and opt-out (`emotion_adaptation_enabled`).
5. **Local & Cloud-Flexible LLM (`backend/app/orchestrator/orchestrator.py`)**:
   - Supports local multilingual models via Ollama (`OLLAMA_BASE_URL`, `OLLAMA_MODEL`), Gemini, or deterministic local fallback.
6. **TTS Adapter Layer (`backend/app/modules/speech/tts.py`)**:
   - `IndicF5Adapter` (MIT) and `IndicParlerTTSAdapter` (Apache-2.0, gated terms) with sentence chunking and per-language `VoiceProfile` persona settings.
7. **Privacy, Telemetry & Release Gates (`backend/app/modules/privacy/`, `backend/evals/`)**:
   - Zero raw audio retention by default; `Turn` + `InferenceTrace` latency tracking; `POST /api/v1/privacy/export` and `POST /api/v1/privacy/delete`.
