from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger("agrirent.intelligence.exceptions")


class AppException(Exception):
    """Base application exception mapped to structured JSON error envelopes."""

    # Initialize structured application exception with code, message, status, and details.
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class DatabaseUnavailableError(AppException):
    # Initialize a 503 database unavailable exception.
    def __init__(self, message: str = "Database connection unavailable") -> None:
        super().__init__(
            code="DATABASE_UNAVAILABLE",
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


# Normalize Pydantic validation error objects into uniform field-level dicts.
def _normalize_validation_errors(errors: Sequence[Any] | Any) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for err in errors:
        loc = err.get("loc", ())
        field = ".".join(str(part) for part in loc) if loc else "request"
        normalized.append(
            {
                "field": field,
                "code": str(err.get("type", "validation_error")),
                "message": str(err.get("msg", "Invalid value")),
            }
        )
    return normalized


# Construct a standardized JSON error response envelope with request metadata.
def _error_payload(
    request: Request,
    code: str,
    message: str,
    details: Any = None,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    timestamp = datetime.now(timezone.utc).isoformat()
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "requestId": request_id,
            "timestamp": timestamp,
        },
        "meta": {
            "requestId": request_id,
            "timestamp": timestamp,
        },
    }


# Register global FastAPI exception handlers for consistent error responses.
def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    # Handle custom AppException instances and serialize them to JSON.
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    # Handle FastAPI request validation and malformed JSON errors.
    async def request_validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        is_malformed_json = any(err.get("type") == "json_invalid" for err in errors)
        if is_malformed_json:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=_error_payload(
                    request,
                    "MALFORMED_JSON",
                    "Request body contains malformed JSON.",
                    _normalize_validation_errors(errors),
                ),
            )
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                request,
                "VALIDATION_ERROR",
                "Request validation failed",
                _normalize_validation_errors(errors),
            ),
        )

    @app.exception_handler(ValidationError)
    # Handle Pydantic schema validation errors.
    async def pydantic_validation_exception_handler(
        request: Request, exc: ValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                request,
                "VALIDATION_ERROR",
                "Schema validation failed",
                _normalize_validation_errors(exc.errors()),
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    # Handle unhandled SQLAlchemy database errors safely with HTTP 503.
    async def sqlalchemy_exception_handler(
        request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.exception("Unhandled SQLAlchemy error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_error_payload(
                request,
                "DATABASE_ERROR",
                "A read-only database query failed safely.",
            ),
        )

    @app.exception_handler(Exception)
    # Catch unexpected exceptions and return a generic 500 error envelope.
    async def generic_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled application error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                request,
                "INTERNAL_SERVER_ERROR",
                "An unexpected error occurred.",
            ),
        )
