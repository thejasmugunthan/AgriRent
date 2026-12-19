from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.agriculture import router as agriculture_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.bookings import router as bookings_router
from app.api.v1.endpoints.categories import router as categories_router
from app.api.v1.endpoints.equipment import availability_router, router as equipment_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.intelligence import router as intelligence_router
from app.api.v1.endpoints.messaging import router as messaging_router
from app.api.v1.endpoints.reviews import router as reviews_router
from app.api.v1.endpoints.uploads import router as uploads_router
from app.api.v1.endpoints.users import locations_router, router as users_router
from app.api.v1.endpoints.ws import router as ws_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(locations_router)
api_router.include_router(categories_router)
api_router.include_router(equipment_router)
api_router.include_router(availability_router)
api_router.include_router(bookings_router)
api_router.include_router(reviews_router)
api_router.include_router(agriculture_router)
api_router.include_router(intelligence_router)
api_router.include_router(messaging_router)
api_router.include_router(uploads_router)
api_router.include_router(ws_router)
