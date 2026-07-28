import sys
from contextlib import asynccontextmanager
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.router import api_router
from app.core.config import get_settings
from app.core.openapi import configure_binary_file_fields
from app.core.readiness import database_schema_is_current
from app.core.request_diagnostics import RequestDiagnosticsMiddleware
from app.db.session import engine

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "Content-Disposition",
        "Server-Timing",
        "X-Process-Time",
        "X-Request-ID",
    ],
)
app.add_middleware(
    RequestDiagnosticsMiddleware,
    enabled=settings.request_diagnostics_enabled,
)
app.include_router(api_router)
configure_binary_file_fields(app)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "environment": settings.app_env,
        "version": settings.app_version,
    }


@app.get(
    "/ready",
    tags=["health"],
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Banco indisponível ou migrations pendentes",
        }
    },
)
async def readiness_check() -> dict[str, str]:
    if not await database_schema_is_current(engine):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Banco indisponível ou com migrations pendentes.",
        )
    return {
        "status": "ready",
        "environment": settings.app_env,
        "version": settings.app_version,
    }
