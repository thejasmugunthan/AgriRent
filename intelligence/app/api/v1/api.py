from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import agriculture, health, pricing, recommend, search

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(recommend.router)
api_router.include_router(search.router)
api_router.include_router(pricing.router)
api_router.include_router(agriculture.router)
