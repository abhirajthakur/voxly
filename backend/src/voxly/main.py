from contextlib import asynccontextmanager

from fastapi import FastAPI

from voxly.ai.providers.factory import create_ai_provider
from voxly.api.appointments import appointments_router
from voxly.api.clinics import clinics_router
from voxly.api.conversations import conversations_router
from voxly.api.doctors import doctors_router
from voxly.api.health import health_router
from voxly.api.messages import messages_router
from voxly.api.patients import patients_router
from voxly.core.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    api_key = (
        settings.gemini_api_key
        if settings.ai_provider == "gemini"
        else settings.groq_api_key
    )

    app.state.ai_provider = None

    if api_key:
        provider = create_ai_provider(settings.ai_provider, settings)
        app.state.ai_provider = provider

    try:
        yield
    finally:
        if app.state.ai_provider is not None:
            await app.state.ai_provider.close()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        description="AI-powered clinic receptionist",
        lifespan=lifespan,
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
