from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import os
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.api import api_router
from app.core.config import get_settings
from app.core.database import check_db_health, engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.middleware.request_context import RequestContextMiddleware
from app.services.storage_service import UPLOAD_DIR

logger = logging.getLogger("agrirent.main")


@asynccontextmanager
# Initialize logging, ensure upload directory exists, verify DB health on startup, and dispose engine on shutdown.
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(debug=settings.DEBUG)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        logger.info(
            "Skipping blocking startup DB health probe on AWS Lambda; /api/v1/health probes RDS on demand."
        )
    else:
        db_status = check_db_health()
        if db_status.get("connected"):
            logger.info(
                "Connected to SQL Server database=%s tables=%s",
                db_status.get("database"),
                db_status.get("table_count"),
            )
        else:
            logger.warning("SQL Server health probe did not connect at startup: %s", db_status)
    yield
    engine.dispose()


# Construct and configure the FastAPI backend application instance.
def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
