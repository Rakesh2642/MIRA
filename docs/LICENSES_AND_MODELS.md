# MIRA License & Model Provenance Register

Per Blueprint Phase 0 & Section 17, every open-source framework, ASR/TTS candidate, and database component is tracked here with its license and deployment conditions.

| Component / Model | Role | License / Access Status | Deployment Notes |
|---|---|---|---|
| **LiveKit Server** | WebRTC SFU transport | Apache-2.0 | Self-host via `infra/livekit/livekit.yaml` or LiveKit Cloud Build plan |
| **LiveKit Agents** | Python voice worker | Apache-2.0 | Verify bundled turn-detection model terms separately |
| **AI4Bharat IndicConformer** | Primary Tamil/Telugu/Hindi ASR | MIT (per AI4Bharat model page) | Benchmark streaming, code-switching, and accents on target hardware |
| **faster-whisper** | English & fallback ASR | MIT | CTranslate2 CPU INT8 / GPU local execution (`faster-whisper` installed) |
| **IndicXlit** | Roman-to-native transliteration | MIT | Post-ASR normalization only; raw transcript always preserved |
| **AI4Bharat IndicF5** | Primary Indic TTS candidate | MIT (per Hugging Face model card) | Requires reference audio + transcript prompt per persona |
| **Indic Parler-TTS** | Secondary Indic + English TTS | Apache-2.0 (gated HF access) | Accept Hugging Face gated terms & verify revision before production |
| **Indic-Speak (Bodhan AI × AI4Bharat)** | Research watchlist | Indic Open Model License v1.0 | 3.36B params; 2+ min single-shot — **excluded from V1 low-latency default** |
| **Ollama (local LLM weights)** | Local multilingual LLM serving | MIT (runtime; verify each model weight license) | Use locally hosted weights (e.g., Qwen2.5 / Gemma / Llama variants) |
| **PostgreSQL + pgvector** | Structured DB & vector search | PostgreSQL License | SQLite fallback active automatically in local dev when Postgres is offline |
