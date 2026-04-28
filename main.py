"""
FastAPI application entry point.

Run with:
    uvicorn main:app --reload --port 8000
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from api.routes import router
from utils.logger import get_logger

log = get_logger("main")

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Multi-Agent Autonomous Trip Planner",
    description=(
        "A production-level agentic AI system with Budget, Time, and Comfort agents "
        "that reason independently, resolve conflicts, and self-correct under constraints."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API routes ────────────────────────────────────────────────────────────────
app.include_router(router, prefix="/api/v1")

# ── Static frontend ───────────────────────────────────────────────────────────
STATIC_DIR = os.path.join(os.path.dirname(__file__), "frontend")
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_frontend():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
else:
    @app.get("/", include_in_schema=False)
    async def root():
        return {
            "message": "Multi-Agent Trip Planner API",
            "docs": "/docs",
            "plan_endpoint": "POST /api/v1/plan",
        }


@app.on_event("startup")
async def on_startup():
    log.info("🚀 Multi-Agent Trip Planner started.")
    log.info("📖 Swagger UI: http://localhost:8000/docs")
    log.info("🗺️  Frontend:   http://localhost:8000/")


@app.on_event("shutdown")
async def on_shutdown():
    log.info("🛑 Trip Planner shutting down.")
