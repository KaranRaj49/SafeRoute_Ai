"""FastAPI application entrypoint for SafeRoute AI."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.agents import router as agent_api_router
from app.api.v1.health import legacy_router as legacy_health_router
from app.api.v1.incidents import router as incident_api_router
from app.api.v1.knowledge import legacy_rag_router
from app.api.v1.router import api_v1_router
from app.api.v1.routes import router as route_api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestIdMiddleware, configure_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown lifecycle hook."""
    settings = get_settings()
    logger.info("Starting %s (%s)", settings.APP_NAME, settings.APP_ENV)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    cfg = settings or get_settings()
    configure_logging(cfg.LOG_LEVEL)

    app = FastAPI(
        title=cfg.APP_NAME,
        version=cfg.APP_VERSION,
        description="RAG-Powered Multi-Agent Road Hazard Detection and Route Assessment API",
        lifespan=lifespan,
    )

    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    app.include_router(incident_api_router)
    app.include_router(route_api_router)
    app.include_router(agent_api_router)
    app.include_router(legacy_health_router)
    app.include_router(legacy_rag_router)

    return app


app = create_app()

