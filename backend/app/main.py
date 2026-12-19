from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import api, auth
from .bootstrap import seed_structure
from .config import get_settings
from .db import SessionLocal


@asynccontextmanager
async def lifespan(app: FastAPI):
    # הטבלאות נוצרות ע"י Alembic (alembic upgrade head) לפני עליית השרת
    with SessionLocal() as db:
        seed_structure(db)
    yield


settings = get_settings()
app = FastAPI(
    title="מסדר",
    lifespan=lifespan,
    docs_url=None if settings.is_prod else "/api/docs",
    openapi_url=None if settings.is_prod else "/api/openapi.json",
    redoc_url=None,
)

app.include_router(auth.router, prefix="/api")
app.include_router(api.router, prefix="/api")
app.include_router(api.public, prefix="/api")


@app.get("/api/health")
def health():
    return {"ok": True}


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc: StarletteHTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


# ------------------------------------------------------------------ קבצים סטטיים (build של Vite)

DIST = settings.frontend_dist


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/") or path == "api":
        raise HTTPException(404, "לא נמצא")
    if not DIST.exists():
        return JSONResponse({"detail": "frontend לא נבנה (npm run build)"}, status_code=404)
    target = (DIST / path).resolve()
    if path and target.is_file() and DIST.resolve() in target.parents:
        headers = {}
        if path.startswith("assets/"):
            headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path in ("sw.js", "manifest.webmanifest"):
            headers["Cache-Control"] = "no-cache"
        media = "application/manifest+json" if path.endswith(".webmanifest") else None
        return FileResponse(target, headers=headers, media_type=media)
    # כל נתיב אחר → index.html (ניתוב בצד הלקוח)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
