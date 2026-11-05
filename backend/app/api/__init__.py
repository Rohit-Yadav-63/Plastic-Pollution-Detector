from fastapi import APIRouter
from .routes_health import router as health_router
from .routes_analyze import router as analyze_router
from .routes_auth import router as auth_router
from .routes_history import router as history_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(analyze_router)
api_router.include_router(auth_router)
api_router.include_router(history_router)

__all__ = ["api_router"]
