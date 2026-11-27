from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth
from app.api.v1.health import router as health
from app.api.v1.team_horses import router as team_horses
from app.config import get_settings
from app.research.api import guest_router
from app.research.api import router as research

settings = get_settings()
app = FastAPI(
    title="Arabian Horse Registry API",
    version="1.0.0",
    description="Research prototype for pedigree, COI, variant inheritance and synthetic breeding assessment.",
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.frontend_origins.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
for router in (auth, health, research, guest_router, team_horses):
    app.include_router(router, prefix="/api/v1")
