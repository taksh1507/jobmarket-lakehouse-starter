"""
api/main.py

JobMarket Lakehouse Analytics REST API entrypoint.
Provides production-grade, versioned, read-only analytical endpoints over validated Gold datasets.
"""
from contextlib import asynccontextmanager
import logging
import os
import sys

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
import uvicorn

from api.config import (
    ALLOWED_ORIGINS,
    API_DESCRIPTION,
    API_HOST,
    API_PORT,
    API_TITLE,
    API_VERSION,
    DATA_MODE,
)
from api.exceptions import JobMarketAPIException
from api.middleware import RequestLoggingMiddleware
from api.routes import (
    companies,
    dashboard,
    geography,
    health,
    hiring,
    metadata,
    overview,
    quality,
    salaries,
    skills,
    sources,
)
from api.services.data_service import data_service

logger = logging.getLogger("api.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifecycle manager.
    Pre-warms the in-memory DataBundle on startup to guarantee fast initial responses.
    """
    logger.info(f"Starting {API_TITLE} v{API_VERSION} in mode '{DATA_MODE}'")
    if not data_service.is_ready:
        loaded = data_service.reload()
        if loaded:
            logger.info("Successfully pre-warmed Lakehouse Gold DataBundle on startup.")
        else:
            logger.warning("Failed to pre-warm DataBundle on startup; datasets may not be ready.")
    yield
    logger.info(f"Shutting down {API_TITLE}.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title=API_TITLE,
        version=API_VERSION,
        description=API_DESCRIPTION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # 1. CORS Middleware (Restrictive localhost defaults, read-only methods)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
    )

    # 2. Request Logging & Tracing Middleware
    app.add_middleware(RequestLoggingMiddleware)

    # 3. Exception Handlers
    @app.exception_handler(JobMarketAPIException)
    async def handle_jobmarket_exception(request: Request, exc: JobMarketAPIException):
        req_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "request_id": req_id,
                }
            },
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        req_id = getattr(request.state, "request_id", None)
        first_err = exc.errors()[0] if exc.errors() else {}
        loc = " -> ".join(str(l) for l in first_err.get("loc", []))
        msg = first_err.get("msg", "Validation error")
        formatted_message = f"Invalid parameter ({loc}): {msg}" if loc else msg

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": formatted_message,
                    "request_id": req_id,
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException):
        req_id = getattr(request.state, "request_id", None)
        # If detail is a dict with code and message, extract them
        if isinstance(exc.detail, dict):
            code = exc.detail.get("code", f"HTTP_{exc.status_code}")
            message = exc.detail.get("message", "An HTTP error occurred.")
        else:
            code = f"HTTP_{exc.status_code}"
            message = str(exc.detail) if exc.detail else "An HTTP error occurred."

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "request_id": req_id,
                }
            },
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def handle_generic_exception(request: Request, exc: Exception):
        req_id = getattr(request.state, "request_id", None)
        logger.exception(f"Unhandled server error on {request.method} {request.url.path}: {exc}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected error occurred while processing the request.",
                    "request_id": req_id,
                }
            },
        )

    # 4. Include Routers
    app.include_router(health.router)
    app.include_router(metadata.router)
    app.include_router(overview.router)
    app.include_router(hiring.router)
    app.include_router(companies.router)
    app.include_router(skills.router)
    app.include_router(salaries.router)
    app.include_router(geography.router)
    app.include_router(sources.router)
    app.include_router(quality.router)
    app.include_router(dashboard.router)

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host=API_HOST,
        port=API_PORT,
        log_level="info",
        reload=False,
    )
