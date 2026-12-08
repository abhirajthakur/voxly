from fastapi import FastAPI

app = FastAPI(
    title="Voxly API",
    description="AI-powered clinic receptionist",
    version="0.1.0",
)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "service": "voxly-api",
    }
