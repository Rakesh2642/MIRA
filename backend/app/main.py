from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as api_v1_router
from app.core.config import get_settings
from app.core.database import init_db
from app.modules.automation.service import browser_manager
from app.modules.reminders.service import shutdown_scheduler, start_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    start_scheduler()
    try:
        yield
    finally:
        shutdown_scheduler()
        await browser_manager.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MIRA API",
        description="Memory Intelligence & Response Assistant - Central Orchestrator & 10 Modules",
        version="0.2.0",
        lifespan=lifespan,
    )

    cors_regex = (
        r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
        if settings.APP_ENV == "development"
        else None
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_origin_regex=cors_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_v1_router)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"message": "MIRA Backend is running", "docs": "/docs"}

    return app


app = create_app()
