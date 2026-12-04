"""AINEX LOCAL Memory Core — FastAPI entry point.

Mounts the Memory Core router under /memories and exposes /health.
Run with: uvicorn ainex_core.main:app --reload
"""

from fastapi import FastAPI

from .memory_api import router as memory_router

app = FastAPI(title="AINEX LOCAL Memory Core", version="0.1.0")

app.include_router(memory_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "ainex-local-memory-core"}
