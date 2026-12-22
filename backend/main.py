import logging
import os
from contextlib import asynccontextmanager
from threading import Event, Thread

import auth
import forecast
from db import Base, db, engine
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from routers import monitoring, mutual_funds, portfolio, prediction, profile, screener
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


@asynccontextmanager
async def lifespan(app):
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)
    forecast.load()
    stop = Event()
    if os.environ.get("FOLIO_REFRESH") == "1" and engine.dialect.name == "sqlite":
        from refresh import run

        Thread(target=run, args=(stop, True), daemon=True).start()
    try:
        yield
    finally:
        stop.set()


app = FastAPI(title="Folio India", lifespan=lifespan)
for module in [
    auth,
    profile,
    screener,
    portfolio,
    prediction,
    monitoring,
    mutual_funds,
]:
    app.include_router(module.router, prefix="/api/v1")


@app.get("/api/v1/health")
def health(s=Depends(db)):
    s.execute(text("SELECT 1"))
    return {
        "database": engine.dialect.name,
        "auth": "Supabase" if auth.supabase else "local",
        "supabase_url": auth.supabase or None,
        "models": len(forecast.registry),
    }


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse(
        {"detail": "Duplicate record or invalid reference."}, status_code=409
    )


@app.exception_handler(Exception)
async def error(request, exc):
    logging.error("path=%s error=%s", request.url.path, type(exc).__name__)
    return JSONResponse({"detail": "Request failed. Please retry."}, status_code=500)


from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if (dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/{route:path}", include_in_schema=False)
    def frontend(route: str):
        if route.startswith("api/"):
            return JSONResponse({"detail": "Unknown API endpoint"}, status_code=404)
        return FileResponse(dist / "index.html")
