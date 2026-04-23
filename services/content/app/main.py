"""Content Service — posts, media, reactions."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import Settings
from .database import init_db
from .api.posts import router as posts_router
from .api.media import router as media_router

settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Content Service",
    version="1.0.0",
    docs_url="/docs" if settings.environment != "prod" else None,
    lifespan=lifespan,
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(posts_router, prefix="/api/v1")
app.include_router(media_router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "content"}
