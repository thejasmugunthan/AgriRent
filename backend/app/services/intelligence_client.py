from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.schemas.intelligence import IntelligenceQueryRequest


class IntelligenceClient:
    """Async HTTP client forwarding search and recommendation requests to the intelligence service."""

    @staticmethod
    async def _post(
        path: str,
        payload: IntelligenceQueryRequest,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        settings = get_settings()
        headers: dict[str, str] = {}
        if request_id:
            headers["X-Request-Id"] = request_id

        request_body = payload.model_dump(exclude_none=True)
        try:
            async with httpx.AsyncClient(
                base_url=settings.INTELLIGENCE_SERVICE_URL,
                timeout=settings.INTELLIGENCE_TIMEOUT_SECONDS,
            ) as client:
                response = await client.post(path, json=request_body, headers=headers)
        except httpx.RequestError as exc:
            raise AppException(
                code="INTELLIGENCE_UNAVAILABLE",
                message="Intelligence service is currently unavailable.",
                status_code=503,
                details={"reason": exc.__class__.__name__},
            ) from exc

        if response.status_code >= 500:
            raise AppException(
                code="INTELLIGENCE_UNAVAILABLE",
                message="Intelligence service returned an upstream error.",
                status_code=503,
                details={"upstreamStatus": response.status_code},
            )

        if response.status_code >= 400:
            detail: Any = None
            try:
                detail = response.json()
            except ValueError:
                detail = response.text
            raise AppException(
                code="INTELLIGENCE_REQUEST_ERROR",
                message="Intelligence service rejected the request.",
                status_code=response.status_code,
                details=detail,
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise AppException(
                code="INTELLIGENCE_INVALID_RESPONSE",
                message="Intelligence service returned invalid JSON.",
                status_code=502,
            ) from exc

        if isinstance(body, dict) and "success" in body and "data" in body:
            return dict(body["data"]) if isinstance(body["data"], dict) else {"result": body["data"]}
        if isinstance(body, dict):
            return body
        return {"result": body}

    @classmethod
    async def search(
        cls,
        payload: IntelligenceQueryRequest,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        return await cls._post("/api/v1/search", payload, request_id=request_id)

    @classmethod
    async def recommend(
        cls,
        payload: IntelligenceQueryRequest,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        return await cls._post("/api/v1/recommend", payload, request_id=request_id)
