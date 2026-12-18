from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.agriculture import router as agriculture_router
from app.api.v1.endpoints.categories import router as categories_router
from app.api.v1.endpoints.equipment import router as equipment_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.intelligence import router as intelligence_router
from app.api.v1.endpoints.reviews import router as reviews_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(categories_router)
api_router.include_router(equipment_router)
api_router.include_router(reviews_router)
api_router.include_router(agriculture_router)
api_router.include_router(intelligence_router)
