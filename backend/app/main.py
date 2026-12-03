"""FastAPI app. Minimal for now; step 4 adds the admin routers and seeding on startup."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (registers the tables)
from app.api import admin, auth_routes, learner
from app.config import settings
from app.db import Base, engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Adaptive Socratic Tutor", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(learner.router)
app.include_router(auth_routes.router)
app.include_router(admin.router)


@app.get("/health")
def health():
    return {"ok": True}
