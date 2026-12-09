from fastapi import APIRouter

from voxly.core.config import get_settings

health_router = APIRouter(tags=["Health"])


@health_router.get("/health")
async def health_check() -> dict[str, str]:
    settings = get_settings()

    return {
        "status": "healthy",
        "service": settings.app_name,
    }
