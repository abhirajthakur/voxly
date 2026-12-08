from fastapi import FastAPI

from voxly.api.health import router as health_router
from voxly.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        description="AI-powered clinic receptionist",
    )

    app.include_router(health_router)

    return app


app = create_app()
