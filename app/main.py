from fastapi import FastAPI

from app.settings import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Safe-by-default API foundation for the AIOps platform.",
)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Return process health; this does not assert dependency or integration health."""
    return {"status": "ok", "service": settings.app_name}


@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    return {"service": settings.app_name, "status": "scaffold", "docs": "/docs"}
