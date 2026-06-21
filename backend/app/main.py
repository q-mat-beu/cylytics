"""FastAPI app entry point: uv run uvicorn app.main:app --reload --port 8000"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.db import get_engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_engine()  # create the DB / run migrations on startup
    yield


app = FastAPI(title="cylytics", version="0.1.0", lifespan=lifespan)

# Vite dev server origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
