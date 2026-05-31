"""
port_dss.main
─────────────
FastAPI application factory with full lifespan management.
"""
import asyncio
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from port_dss.api.v1 import berths, cranes, schedule, vessels, trucks
from port_dss.api.v1.ws import register_event_handlers, router as ws_router, start_redis_relay
from port_dss.core.config import settings
from port_dss.core.database import engine
from port_dss.core.redis import close_redis

log = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ───────────────────────────────────────────────────────────────
    log.info("startup", app=settings.APP_NAME, env=settings.ENVIRONMENT)

    # Wire event bus → WebSocket broadcast
    register_event_handlers()

    # Start Redis pub/sub relay in the background
    relay_task = asyncio.create_task(start_redis_relay())

    yield

    # ── Shutdown ──────────────────────────────────────────────────────────────
    relay_task.cancel()
    try:
        await relay_task
    except asyncio.CancelledError:
        pass

    await engine.dispose()
    await close_redis()
    log.info("shutdown_complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AI-powered Port Decision Support System",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(o) for o in settings.ALLOWED_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ───────────────────────────────────────────────────────────────
    prefix = "/api/v1"
    app.include_router(vessels.router,  prefix=prefix)
    app.include_router(berths.router,   prefix=prefix)
    app.include_router(trucks.router,   prefix=prefix)
    app.include_router(cranes.router,   prefix=prefix)
    app.include_router(schedule.router, prefix=prefix)
    app.include_router(ws_router,       prefix=prefix)

    # ── Prometheus metrics ────────────────────────────────────────────────────
    Instrumentator().instrument(app).expose(app, endpoint="/metrics")

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get("/health", tags=["Health"])
    async def health():
        return {"status": "ok", "version": settings.APP_VERSION}

    return app


app = create_app()
