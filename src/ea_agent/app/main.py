"""FastAPI application factory."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ea_agent.app.routes import router
from ea_agent.app.schemas.schemas import ErrorResponse
from ea_agent.observability.logging_config import setup_logging
from ea_agent.observability.metrics import setup_prometheus

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    """Start the APScheduler on startup; stop it cleanly on shutdown."""
    from ea_agent.jobs.scheduler import start_scheduler, stop_scheduler

    start_scheduler()
    yield
    stop_scheduler()


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    from ea_agent.core.config import get_settings
    settings = get_settings()

    setup_logging(level=settings.log_level)

    app = FastAPI(
        title="Executive AI Assistant",
        description="A LangGraph-powered chief-of-staff agent.",
        version="0.1.0",
        lifespan=_lifespan,
    )

    app.include_router(router)
    setup_prometheus(app)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error while processing %s %s", request.method, request.url)
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(error="internal_server_error", detail=str(exc)).model_dump(),
        )

    return app


app = create_app()
