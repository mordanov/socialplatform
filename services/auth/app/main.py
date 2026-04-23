"""Auth Service — FastAPI application."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import Settings
from .database import init_db
from .api import router


settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Auth Service",
    version="1.0.0",
    docs_url="/docs" if settings.environment != "prod" else None,
    lifespan=lifespan,
)


app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "auth"}
