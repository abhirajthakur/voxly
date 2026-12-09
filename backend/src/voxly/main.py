from fastapi import FastAPI

from voxly.api.appointments import router as appointments_router
from voxly.api.clinics import router as clinics_router
from voxly.api.conversations import router as conversations_router
from voxly.api.doctors import router as doctors_router
from voxly.api.health import router as health_router
from voxly.api.messages import router as messages_router
from voxly.api.patients import router as patients_router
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

    app.include_router(clinics_router, prefix="/api")
    app.include_router(doctors_router, prefix="/api")
    app.include_router(patients_router, prefix="/api")
    app.include_router(appointments_router, prefix="/api")
    app.include_router(conversations_router, prefix="/api")
    app.include_router(messages_router, prefix="/api")

    return app


app = create_app()
