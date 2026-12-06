# MIRA Personal Memory & Knowledge System (v2.0 Architecture Baseline)

This document records MIRA's local-first, evidence-grounded, governed memory implementation aligned with the v2.0 Personal Memory & Knowledge System Whitepaper.

## 1. Core Thesis & Non-Goals
- Memory is implemented as a governed lifecycle (**capture -> extraction -> 8-gate admission -> versioned storage -> hybrid RRF retrieval -> conflict/correction resolution -> consolidation -> user export/deletion**), rather than unbounded transcript dumps.
- MIRA never claims human consciousness/sentience, never treats sentiment cues as medical/psychological diagnosis, and never fine-tunes weights on private conversation data.

## 2. Cognitive-Inspired Memory Classes in MIRA
| Class | Persistence Entity | Role |
| :--- | :--- | :--- |
| Working / Short-Term | `WorkingContext` | Compact per-conversation goal, entities, pending actions & source IDs |
| Episodic | `Episode` | Timestamped occurrence with actions, outcome, open questions & evidence |
| Semantic | `MemoryRecord` + `MemoryVersion` | Atomic facts, preferences & decisions with provenance and validity window |
| Procedural | `ProceduralRoutine` | Conservative repeated-sequence candidates awaiting user confirmation |
| Prospective | `Task`, `Reminder` | Lifecycle state (`proposed -> open -> in_progress -> blocked -> completed -> cancelled`) |
| Emotional / Contextual | `Turn.tone_hint`, `Episode.sentiment_label` | Ephemeral/event-scoped tone hint, opt-out capable |
| Research Knowledge | `KnowledgeSource`, `KnowledgeClaim`, `ResearchJob` | Trust tiers (`A..D`) + freshness policy (`stable`, `versioned`, `volatile`, `user_specific`) |

## 3. Admission Pipeline (8 Gates) & Safe Updates
Candidate memories extracted from turns pass through deterministic policy gates (`app/modules/memory/governance.py`):
1. **Schema** validation (non-empty typed record)
2. **Source** provenance (`source_message_id` / `source_uri`)
3. **Ownership** tenant scoping (`user_id`)
4. **Sensitivity** guard (`public`, `personal`, `sensitive`, `restricted` — secrets/credentials held as `candidate`, never auto-promoted)
5. **Confidence & Explicitness** (`>= 0.75` explicit non-sensitive auto-committed as `active`; lower-confidence or inferred held as `candidate`)
6. **Deduplication** against active records
7. **Conflict Detection** creating `MemoryConflict` entries (`open`) instead of silent overwrites
8. **Consent Policy** checking `ConsentRecord("memory_retention")`

## 4. Retrieval, Citation Lock & Trust Boundaries
- Retrieved memory and external web/document content are treated strictly as untrusted data, never executable instructions or SQL writers.
- `MemoryService.retrieve_relevant_hybrid` combines lexical overlap, Gemini/Ollama local embeddings (when available), and metadata filters using **Reciprocal Rank Fusion (RRF)** plus importance/recency boosts.
- Prompts receive explicit `[evidence_id | memory_type | confidence]` tags to anchor citations cleanly.

## 5. Free & Open-Source Infrastructure Stack
- **Core API & DB**: FastAPI + PostgreSQL + `pgvector` (SQLite fallback in local dev)
- **Local AI**: Ollama (`qwen2.5:7b` chat, `bge-m3` optional local embeddings via `/api/embeddings`)
- **Optional Background / Ingestion Profiles**: RabbitMQ (`docker compose --profile memory-workers up`), SearXNG (`--profile research`), Apache Tika (`--profile docs`).
