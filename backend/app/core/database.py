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


async def init_db() -> None:
    """Ensure pgvector extension (on Postgres) and create initial tables if needed."""
    global engine, _active_backend
    import app.models.core  # noqa: F401

    try:
        async with engine.begin() as conn:
            if settings.is_postgres:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.run_sync(Base.metadata.create_all)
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
