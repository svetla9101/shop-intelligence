"""Shop Intelligence API application."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routers import history, products, search
from app.config import get_settings
from app.database.base import init_db
from app.logging import setup_logging

settings = get_settings()
setup_logging(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Shop Intelligence API",
    description="API for searching and tracking product prices from online shops",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(search.router)
app.include_router(products.router)
app.include_router(history.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
