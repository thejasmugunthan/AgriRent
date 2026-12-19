from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import check_db_health

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", summary="Service liveness check")
# Return intelligence service liveness status and configuration metadata.
def health_check(request: Request) -> dict[str, object]:
    settings = get_settings()
    return {
        "success": True,
        "data": {
            "status": "ok",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
            "readOnly": settings.DB_READ_ONLY,
        },
        "meta": {
            "requestId": getattr(request.state, "request_id", None),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    }


@router.get("/db", summary="SQL Server AgriRentDB readiness check")
# Check read-only SQL Server connectivity and return database readiness status.
def database_health_check(request: Request) -> JSONResponse:
    result = check_db_health()
    request_id = getattr(request.state, "request_id", None)
    timestamp = datetime.now(timezone.utc).isoformat()
    if not result.get("connected"):
        return JSONResponse(
            status_code=503,
            content={
                "success": False,
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "SQL Server AgriRentDB is unreachable",
                    "details": result,
                    "requestId": request_id,
                    "timestamp": timestamp,
                },
                "meta": {"requestId": request_id, "timestamp": timestamp},
            },
        )
    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "data": result,
            "meta": {"requestId": request_id, "timestamp": timestamp},
        },
    )
