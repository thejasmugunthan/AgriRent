from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import check_db_health

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", summary="Service liveness check")
# Return backend API liveness status and version metadata.
def health_check(request: Request) -> dict[str, object]:
    settings = get_settings()
    return {
        "success": True,
        "data": {
            "status": "ok",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        },
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get("/db", summary="SQL Server AgriRentDB readiness check")
# Check SQL Server connectivity and return database readiness status.
def database_health_check(request: Request) -> JSONResponse:
    result = check_db_health()
    request_id = getattr(request.state, "request_id", None)
    if not result.get("connected"):
        return JSONResponse(
            status_code=503,
            content={
                "success": False,
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "SQL Server AgriRentDB is unreachable",
                    "details": result,
                },
                "meta": {"requestId": request_id},
            },
        )
    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "data": result,
            "meta": {"requestId": request_id},
        },
    )
