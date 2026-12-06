import logging
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base SQLAlchemy declarative model."""


settings = get_settings()
_active_backend = "postgresql" if settings.is_postgres else "sqlite"

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


def get_active_database_backend() -> str:
    return _active_backend


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with AsyncSessionLocal() as session:
        yield session


async def _apply_incremental_schema_upgrades(conn, is_postgres: bool) -> None:
    """Safely add v2 columns to existing local databases without manual migrations."""
    migrations = {
        "memories": [
            ("memory_type", "VARCHAR(32) DEFAULT 'fact'"),
            ("title", "VARCHAR(255) DEFAULT ''"),
            ("status", "VARCHAR(32) DEFAULT 'active'"),
            ("confidence", "FLOAT DEFAULT 0.9"),
            ("importance", "INTEGER DEFAULT 50"),
            ("sensitivity", "VARCHAR(32) DEFAULT 'personal'"),
            ("explicitness", "VARCHAR(32) DEFAULT 'explicit'"),
            ("source_message_id", "VARCHAR(36)"),
            ("source_uri", "VARCHAR(512)"),
            ("valid_from", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
            ("valid_to", "TIMESTAMP"),
            ("supersedes_id", "VARCHAR(36)"),
            ("structured_payload_json", "TEXT DEFAULT '{}'"),
        ],
        "tasks": [
            ("source_message_id", "VARCHAR(36)"),
            ("completion_evidence", "TEXT"),
            ("completed_at", "TIMESTAMP"),
            ("scope", "VARCHAR(32) DEFAULT 'UNCLASSIFIED'"),
            ("importance", "INTEGER DEFAULT 3"),
            ("urgency", "INTEGER DEFAULT 3"),
            ("estimated_minutes", "INTEGER DEFAULT 30"),
            ("remaining_minutes", "INTEGER DEFAULT 30"),
            ("flexibility", "VARCHAR(32) DEFAULT 'flexible'"),
            ("deadline_at", "TIMESTAMP"),
            ("is_hard_deadline", "BOOLEAN DEFAULT FALSE"),
            ("parent_task_id", "VARCHAR(36)"),
            ("depends_on_task_id", "VARCHAR(36)"),
            ("version", "INTEGER DEFAULT 1"),
        ],
        "interviews": [
            ("mode", "VARCHAR(32) DEFAULT 'realistic'"),
            ("experience_years", "INTEGER DEFAULT 2"),
            ("target_role", "VARCHAR(255) DEFAULT ''"),
            ("company_name", "VARCHAR(255) DEFAULT ''"),
            ("feedback_timing", "VARCHAR(32) DEFAULT 'end_of_session'"),
            ("practice_plan_json", "TEXT DEFAULT '[]'"),
        ],
        "interview_questions": [
            ("skill", "VARCHAR(128) DEFAULT 'general'"),
            ("source_type", "VARCHAR(32) DEFAULT 'general_practice'"),
            ("source_url", "VARCHAR(512)"),
            ("is_follow_up", "BOOLEAN DEFAULT FALSE"),
            ("parent_question_id", "VARCHAR(36)"),
        ],
        "interview_answers": [
            ("dimension_scores_json", "TEXT DEFAULT '{}'"),
            ("evidence_quote", "TEXT DEFAULT ''"),
            ("mistakes_json", "TEXT DEFAULT '[]'"),
            ("improved_answer", "TEXT DEFAULT ''"),
        ],
    }

    for table, cols in migrations.items():
        if is_postgres:
            res = await conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = :tbl"
                ),
                {"tbl": table},
            )
            existing = {row[0] for row in res.fetchall()}
        else:
            res = await conn.execute(text(f"PRAGMA table_info({table})"))
            existing = {row[1] for row in res.fetchall()}

        for col_name, col_ddl in cols:
            if col_name not in existing:
                await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_ddl}"))


async def init_db() -> None:
    """Ensure pgvector extension (on Postgres) and create initial tables if needed."""
    global engine, _active_backend
    import app.models.core  # noqa: F401

    try:
        async with engine.begin() as conn:
            if settings.is_postgres:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.run_sync(Base.metadata.create_all)
            await _apply_incremental_schema_upgrades(conn, is_postgres=settings.is_postgres)
        _active_backend = "postgresql" if settings.is_postgres else "sqlite"
    except Exception as exc:
        if not settings.is_postgres or settings.APP_ENV != "development":
            raise
        logger.warning(
            "PostgreSQL connection failed (%s); falling back to local SQLite (./mira_dev.db).",
            exc,
        )
        await engine.dispose()
        engine = create_async_engine(
            "sqlite+aiosqlite:///./mira_dev.db",
            echo=False,
            future=True,
        )
        AsyncSessionLocal.configure(bind=engine)
        _active_backend = "sqlite (fallback)"
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await _apply_incremental_schema_upgrades(conn, is_postgres=False)
