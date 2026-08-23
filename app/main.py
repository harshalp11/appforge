"""
AppForge — FastAPI entrypoint.

Session 1 scope: app boots, health check responds, DB/Redis connectivity
is wired but not yet exercised by real endpoints. Routers for /builds
get mounted here starting Session 2 (see app/api/builds.py).
"""

from fastapi import FastAPI

from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title="AppForge",
    description="Autonomous multi-agent app-builder — plans, codes, tests, "
    "fixes, and deploys small web apps from a plain-English prompt.",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    """Liveness check. Confirms the app process is up and settings loaded."""
    return {
        "status": "ok",
        "environment": settings.environment,
    }


from app.api.builds import router as builds_router
from app.db.database import engine
from app.db.models import Base

Base.metadata.create_all(bind=engine)
app.include_router(builds_router, prefix="/builds", tags=["builds"])
