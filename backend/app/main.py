from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import audits, health, projects
from app.core.database import init_db
from app.services.seed import seed_demo_projects


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await seed_demo_projects()
    yield


app = FastAPI(
    title="SpecForge AI Backend",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(projects.router)
app.include_router(audits.router)
