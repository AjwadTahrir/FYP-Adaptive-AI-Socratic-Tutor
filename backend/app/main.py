"""FastAPI app: CORS, routers, table creation and (optionally) seeding on startup.

Run locally:  uvicorn app.main:app --reload   (from backend/)
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (registers the tables)
from app.api import admin, auth_routes, learner
from app.config import check_production_settings, settings
from app.db import Base, SessionLocal, add_missing_columns, engine
from app.seed import seed_all

log = logging.getLogger("tutor")


def startup() -> None:
    errors, warnings = check_production_settings(settings)
    for w in warnings:
        log.warning(w)
    if errors:
        raise RuntimeError("refusing to start: " + "; ".join(errors))
    Base.metadata.create_all(engine)
    added = add_missing_columns(engine)
    if added:
        log.info("added columns: %s", added)
    if settings.seed_on_startup:
        with SessionLocal() as db:
            log.info("seed: %s", seed_all(db))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    startup()
    yield


app = FastAPI(title="Adaptive Socratic Tutor", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Content-Disposition"])   # the export download name
app.include_router(learner.router)
app.include_router(auth_routes.router)
app.include_router(admin.router)


@app.get("/health")
def health():
    return {"ok": True, "llm_provider": settings.llm_provider}
