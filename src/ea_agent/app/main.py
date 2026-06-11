"""FastAPI application factory."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ea_agent.app.routes import router
from ea_agent.app.schemas.schemas import ErrorResponse

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title="Executive AI Assistant",
        description="A LangGraph-powered chief-of-staff agent.",
        version="0.1.0",
    )

    app.include_router(router)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error while processing %s %s", request.method, request.url)
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(error="internal_server_error", detail=str(exc)).model_dump(),
        )

    return app


app = create_app()
