"""FastAPI application entry point for IPL Franchise Intelligence Platform."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import analytics, auth, franchises, intelligence, players
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Multi-tenant SaaS API for IPL Franchise Intelligence, Scouting, and Cricket Analytics.",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


app.include_router(auth.router, prefix="/api/v1")
app.include_router(franchises.router, prefix="/api/v1")
app.include_router(players.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(intelligence.router, prefix="/api/v1")
